"""FastAPI backend for Little Yogis World Master Engine & ElevenLabsOfficial Integration."""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.parse
from pathlib import Path
from typing import Any, Optional

from fastapi import (
    Cookie,
    Depends,
    FastAPI,
    File,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from app.auth import (
    AppUser,
    authenticate_user,
    create_user,
    issue_session_token,
    resolve_user_from_token,
    revoke_session_token,
)
from app.config import Settings, load_settings
from app.db import Database
from app.elevenlabs_client import (
    ALLOWED_AUDIO_EXTS,
    ALLOWED_ENGINES,
    MAX_UPLOAD_BYTES,
    ElevenLabsClient,
    UpstreamAPIError,
    contains_non_latin,
    format_credits,
)
from app.master_template import (
    GUI_PRESETS,
    INTRO_STYLES,
    SLOT_MAX_CHARS,
    VOICE_STYLE_PRESETS,
    bind_channel_voice,
    get_episode_blueprint,
    list_user_channels,
    plan_unique_episode,
    register_channel,
)
from app.rate_budget import BudgetExceededError, LiveLimits, SharedRateBudget

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


# ----------------------------------------------------------------------
# Request / Response Models
# ----------------------------------------------------------------------

class AuthCredentials(BaseModel):
    email: str
    password: str


class RegisterRequest(AuthCredentials):
    role: str = "user"


class CloneRequest(BaseModel):
    source_voice_file: str
    name: str = Field(..., min_length=1, max_length=60)
    engine: str = "el"
    gender: Optional[str] = None
    age: Optional[str] = None
    style: Optional[str] = None
    scenario: Optional[str] = None


class TTSRequest(BaseModel):
    input: str
    voice_id: str
    engine: str = "el"
    speed: Optional[float] = None
    async_mode: bool = Field(default=False, alias="async")
    advanced: Optional[int] = None
    stability: Optional[float] = None
    similarity: Optional[float] = None
    style: Optional[float] = None
    model: Optional[str] = None
    idempotency_key: Optional[str] = None

    model_config = {"populate_by_name": True}


class CarryRequest(BaseModel):
    voice: str
    target: str


class RenameVoiceRequest(BaseModel):
    voice_id: str
    name: str = Field(..., min_length=1, max_length=60)
    engine: str = "el"


class ChannelCreateRequest(BaseModel):
    channel_name: str = Field(..., min_length=2, max_length=80)
    logo_ref: str = Field(..., min_length=1)
    charactersheet_ref: str = Field(..., min_length=1)
    music_api: dict[str, Any] = Field(default_factory=dict)
    sfx_api: dict[str, Any] = Field(default_factory=dict)
    voice_style_prompt: str = VOICE_STYLE_PRESETS["sharp_kids_voice"]["prompt"]
    voice_id: Optional[str] = None
    engine: str = "elpro"


class BindChannelVoiceRequest(BaseModel):
    voice_id: str
    engine: str = "elpro"
    voice_style_prompt: Optional[str] = None


class EpisodePlanRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=120)
    pose_count: int = Field(default=12, ge=3, le=20)
    pose_duration_sec: float = Field(default=30.0, ge=10.0, le=60.0)


# ----------------------------------------------------------------------
# Service Layer
# ----------------------------------------------------------------------

class StudioServices:
    """Dependency container cleanly injectible for production and unit tests."""

    def __init__(
        self,
        settings: Settings,
        db: Optional[Database] = None,
        client: Optional[ElevenLabsClient] = None,
    ):
        self.settings = settings
        self.db = db or Database(settings.db_path)
        self.client = client or ElevenLabsClient(settings)
        self.budget = SharedRateBudget(self.db)

    def _get_cached(self, key: str) -> Optional[dict[str, Any]]:
        now = time.time()
        with self.db.read_conn() as conn:
            row = conn.execute(
                "SELECT payload_json, expires_at FROM cache_store WHERE cache_key = ?",
                (key,),
            ).fetchone()
        if row and float(row["expires_at"]) > now:
            return json.loads(row["payload_json"])
        return None

    def _set_cached(self, key: str, payload: dict[str, Any], ttl_sec: float) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO cache_store (cache_key, payload_json, expires_at) VALUES (?, ?, ?)",
                (key, json.dumps(payload), time.time() + ttl_sec),
            )

    def invalidate_me_cache(self) -> None:
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM cache_store WHERE cache_key = 'upstream:me'")

    def get_me_and_limits(self, force_refresh: bool = False) -> tuple[dict[str, Any], LiveLimits]:
        if not force_refresh:
            cached = self._get_cached("upstream:me")
            if cached is not None:
                return cached, LiveLimits.from_me_payload(cached)

        raw = self.client.get_me()
        safe = {
            "username": raw.get("username"),
            "plan": raw.get("plan"),
            "credits": format_credits(raw.get("credits")),
            "chars_per_generation": raw.get("chars_per_generation"),
            "concurrent_jobs": raw.get("concurrent_jobs"),
            "rate_limit_per_min": raw.get("rate_limit_per_min"),
            "poll_limit_per_min": raw.get("poll_limit_per_min", raw.get("rate_limit_per_min")),
            "history_kept": raw.get("history_kept"),
            "engines": raw.get("engines", []),
        }
        self._set_cached("upstream:me", safe, self.settings.me_cache_ttl_seconds)
        return safe, LiveLimits.from_me_payload(safe)

    def get_local_daily_chars_used(self, user_id: str) -> int:
        day_start = time.time() - 86400.0
        with self.db.read_conn() as conn:
            row = conn.execute(
                "SELECT COALESCE(SUM(char_count), 0) AS total FROM task_ownership WHERE user_id = ? AND task_kind = 'tts' AND created_at >= ?",
                (user_id, day_start),
            ).fetchone()
            return int(row["total"]) if row else 0

    def record_task(
        self,
        *,
        task_id: str,
        user_id: str,
        task_kind: str,
        engine: str,
        voice_id: Optional[str],
        status: str,
        input_preview: str = "",
        char_count: int = 0,
        audio_url: Optional[str] = None,
        credits_left: Any = None,
        idempotency_key: Optional[str] = None,
    ) -> None:
        now = time.time()
        deadline = now + self.settings.poll_deadline_seconds
        c_str = None if credits_left is None else str(format_credits(credits_left))
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO task_ownership (
                    task_id, user_id, task_kind, engine, voice_id, status,
                    input_preview, char_count, audio_url, credits_left,
                    error_message, idempotency_key, deadline_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?)
                """,
                (
                    task_id,
                    user_id,
                    task_kind,
                    engine,
                    voice_id,
                    status,
                    input_preview[:120],
                    int(char_count),
                    audio_url,
                    c_str,
                    idempotency_key,
                    deadline,
                    now,
                    now,
                ),
            )

    def reconcile_history_for_user(self, user_id: str, is_admin: bool = False) -> list[dict[str, Any]]:
        """Fetch /v1/history and strictly filter by local task_ownership unless admin."""
        _, limits = self.get_me_and_limits()
        self.budget.admit_general_call(limits)
        up = self.client.get_history()
        rows = up.get("history", [])

        with self.db.transaction() as conn:
            if is_admin:
                return rows
            owned_rows = conn.execute(
                "SELECT task_id FROM task_ownership WHERE user_id = ? AND task_kind = 'tts'",
                (user_id,),
            ).fetchall()
            owned_ids = {r["task_id"] for r in owned_rows}

            filtered = []
            for h in rows:
                tid = h.get("task_id")
                if tid in owned_ids:
                    filtered.append(h)
                    # Keep local record synchronized on reconciled terminal completions
                    if h.get("audio_url"):
                        conn.execute(
                            "UPDATE task_ownership SET status = 'completed', audio_url = ?, updated_at = ? WHERE task_id = ?",
                            (h["audio_url"], time.time(), tid),
                        )
            return filtered


def _extract_bearer_token(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
        return parts[1].strip()
    return None


def _raise_for_upstream(err: UpstreamAPIError) -> None:
    headers = {}
    if err.retry_after is not None:
        headers["Retry-After"] = str(err.retry_after)
    raise HTTPException(status_code=err.status, detail=err.to_dict(), headers=headers or None)


def _raise_for_budget(err: BudgetExceededError) -> None:
    raise HTTPException(
        status_code=429,
        detail={"status": 429, "code": err.code, "message": err.message, "retryable": True, "retry_after": err.retry_after},
        headers={"Retry-After": str(err.retry_after)},
    )


def create_app(
    settings: Optional[Settings] = None,
    services: Optional[StudioServices] = None,
) -> FastAPI:
    cfg = settings or load_settings()
    svc = services or StudioServices(cfg)
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

    # Optional env-configured bootstrap owner account (never reads hardcoded password)
    boot_email = os.environ.get("APP_BOOTSTRAP_ADMIN_EMAIL", "").strip()
    boot_pw = os.environ.get("APP_BOOTSTRAP_ADMIN_PASSWORD", "").strip()
    if boot_email and boot_pw and len(boot_pw) >= 8:
        with svc.db.read_conn() as conn:
            existing = conn.execute("SELECT id FROM users WHERE email = ?", (boot_email.lower(),)).fetchone()
        if not existing:
            create_user(svc.db, boot_email, boot_pw, role="admin")

    app = FastAPI(title="Little Yogis World Master Engine", version="1.0.0")
    app.state.services = svc

    def get_current_user(
        authorization: Optional[str] = Header(default=None),
        lyw_session: Optional[str] = Cookie(default=None),
    ) -> AppUser:
        raw = _extract_bearer_token(authorization) or lyw_session
        user = resolve_user_from_token(svc.db, raw or "", cfg.session_secret)
        if not user:
            raise HTTPException(status_code=401, detail={"code": "unauthorized", "message": "Authentication required."})
        return user

    # ------------------------------------------------------------------
    # Health & Web Studio UI
    # ------------------------------------------------------------------

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "api_configured": cfg.has_api_key(),
            "base_url": cfg.elevenlabs_base_url,
        }

    @app.get("/", response_class=HTMLResponse)
    def studio_ui(request: Request):
        return templates.TemplateResponse(request, "index.html", {"app_name": "Little Yogis World Master Studio"})

    # ------------------------------------------------------------------
    # Authentication Routes
    # ------------------------------------------------------------------

    @app.post("/api/auth/register")
    def auth_register(body: RegisterRequest, response: Response) -> dict[str, Any]:
        # Only allow standard 'user' self-registration (admin created via bootstrap/DB)
        user = create_user(svc.db, body.email, body.password, role="user")
        token = issue_session_token(svc.db, user.id, cfg.session_secret)
        response.set_cookie(
            "lyw_session",
            token,
            httponly=True,
            samesite="lax",
            secure=cfg.cookie_secure,
            max_age=86400 * 7,
        )
        return {"token": token, "user": {"id": user.id, "email": user.email, "role": user.role}}

    @app.post("/api/auth/login")
    def auth_login(body: AuthCredentials, response: Response) -> dict[str, Any]:
        user = authenticate_user(svc.db, body.email, body.password)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid email or password.")
        token = issue_session_token(svc.db, user.id, cfg.session_secret)
        response.set_cookie(
            "lyw_session",
            token,
            httponly=True,
            samesite="lax",
            secure=cfg.cookie_secure,
            max_age=86400 * 7,
        )
        return {"token": token, "user": {"id": user.id, "email": user.email, "role": user.role}}

    @app.post("/api/auth/logout")
    def auth_logout(
        response: Response,
        authorization: Optional[str] = Header(default=None),
        lyw_session: Optional[str] = Cookie(default=None),
    ) -> dict[str, bool]:
        raw = _extract_bearer_token(authorization) or lyw_session
        if raw:
            revoke_session_token(svc.db, raw, cfg.session_secret)
        response.delete_cookie("lyw_session")
        return {"ok": True}

    @app.get("/api/auth/me")
    def auth_me(user: AppUser = Depends(get_current_user)) -> dict[str, Any]:
        return {
            "id": user.id,
            "email": user.email,
            "role": user.role,
            "daily_char_quota": user.daily_char_quota,
            "local_daily_chars_used": svc.get_local_daily_chars_used(user.id),
        }

    # ------------------------------------------------------------------
    # ElevenLabsOfficial Integration Routes (Server-Side Only)
    # ------------------------------------------------------------------

    @app.get("/api/elevenlabs/me")
    def el_me(
        refresh: bool = Query(default=False),
        user: AppUser = Depends(get_current_user),
    ) -> dict[str, Any]:
        try:
            me, limits = svc.get_me_and_limits(force_refresh=refresh)
        except UpstreamAPIError as err:
            _raise_for_upstream(err)
        return {
            **me,
            "shared_account_notice": "Credits represent the shared upstream ElevenLabsOfficial account balance.",
            "active_shared_jobs": svc.budget.active_upstream_jobs(),
            "suggested_poll_interval_sec": svc.budget.stagger_poll_interval(limits, svc.budget.active_upstream_jobs()),
            "local_usage": {
                "user_id": user.id,
                "daily_char_quota": user.daily_char_quota,
                "daily_chars_used": svc.get_local_daily_chars_used(user.id),
            },
        }

    @app.get("/api/elevenlabs/library")
    def el_library(
        q: str = "",
        lang: str = "",
        gender: str = "",
        age: str = "",
        category: str = "",
        page: int = Query(default=1, ge=1),
        per: int = Query(default=50, ge=1, le=100),
        user: AppUser = Depends(get_current_user),
    ) -> dict[str, Any]:
        _ = user
        cache_key = f"lib:{q}:{lang}:{gender}:{age}:{category}:{page}:{per}"
        cached = svc._get_cached(cache_key)
        if cached is not None:
            return cached
        try:
            _, limits = svc.get_me_and_limits()
            svc.budget.admit_general_call(limits)
            res = svc.client.get_library(q=q, lang=lang, gender=gender, age=age, category=category, page=page, per=per)
        except BudgetExceededError as err:
            _raise_for_budget(err)
        except UpstreamAPIError as err:
            _raise_for_upstream(err)
        svc._set_cached(cache_key, res, cfg.library_cache_ttl_seconds)
        return res

    @app.get("/api/elevenlabs/voices")
    def el_list_owned_voices(user: AppUser = Depends(get_current_user)) -> dict[str, Any]:
        """Return only personal clones owned by the authenticated user (admin sees all)."""
        try:
            _, limits = svc.get_me_and_limits()
            svc.budget.admit_general_call(limits)
            up = svc.client.list_voices("my_all")
        except BudgetExceededError as err:
            _raise_for_budget(err)
        except UpstreamAPIError as err:
            _raise_for_upstream(err)

        voices = up.get("voices", [])
        if user.role == "admin":
            return {"voices": voices, "scope": "admin_all"}

        with svc.db.read_conn() as conn:
            owned_rows = conn.execute(
                "SELECT voice_id FROM voice_ownership WHERE user_id = ? AND deleted = 0",
                (user.id,),
            ).fetchall()
        owned_ids = {r["voice_id"] for r in owned_rows}
        return {"voices": [v for v in voices if v.get("voice_id") in owned_ids], "scope": "user_owned"}

    @app.post("/api/elevenlabs/upload")
    async def el_upload_sample(
        file: UploadFile = File(...),
        user: AppUser = Depends(get_current_user),
    ) -> dict[str, Any]:
        filename = Path(file.filename or "sample.mp3").name
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_AUDIO_EXTS:
            raise HTTPException(
                status_code=400,
                detail={"code": "invalid_file_type", "message": f"Only audio files ({', '.join(sorted(ALLOWED_AUDIO_EXTS))}) are allowed."},
            )
        content_type = (file.content_type or "audio/mpeg").lower()
        if not (content_type.startswith("audio/") or content_type == "application/octet-stream"):
            raise HTTPException(status_code=400, detail={"code": "invalid_mime", "message": "Only audio files are supported."})

        raw_bytes = await file.read(MAX_UPLOAD_BYTES + 1)
        size = len(raw_bytes)
        if size == 0:
            raise HTTPException(status_code=400, detail={"code": "empty_file", "message": "Uploaded audio file is empty."})
        if size > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail={"code": "payload_too_large", "message": "Audio sample exceeds 100 MB limit."})

        import io
        try:
            _, limits = svc.get_me_and_limits()
            svc.budget.admit_general_call(limits)
            res = svc.client.upload_sample(io.BytesIO(raw_bytes), filename, content_type)
        except BudgetExceededError as err:
            _raise_for_budget(err)
        except UpstreamAPIError as err:
            _raise_for_upstream(err)

        r2_url = str(res["r2_url"])
        rec_id = f"upl_{hashlib.sha256(r2_url.encode('utf-8')).hexdigest()[:12]}"
        with svc.db.transaction() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO upload_records (id, user_id, r2_url, filename, size_bytes, mime_type, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (rec_id, user.id, r2_url, filename, size, content_type, time.time()),
            )
        return {"upload_id": rec_id, "r2_url": r2_url, "filename": filename, "size_bytes": size}

    @app.post("/api/elevenlabs/clone")
    def el_create_clone(body: CloneRequest, user: AppUser = Depends(get_current_user)) -> dict[str, Any]:
        # Strictly reject arbitrary source URLs not produced by user's /upload
        with svc.db.read_conn() as conn:
            upl = conn.execute(
                "SELECT id FROM upload_records WHERE user_id = ? AND r2_url = ?",
                (user.id, body.source_voice_file),
            ).fetchone()
            active_clone = conn.execute(
                "SELECT task_id FROM task_ownership WHERE user_id = ? AND task_kind = 'clone' AND status IN ('queued', 'processing')",
                (user.id,),
            ).fetchone()
        if not upl and user.role != "admin":
            raise HTTPException(
                status_code=403,
                detail={"code": "unowned_upload", "message": "source_voice_file must reference a sample uploaded by your account."},
            )
        if active_clone:
            raise HTTPException(
                status_code=409,
                detail={"code": "duplicate_clone_blocked", "message": f"Clone task {active_clone['task_id']} is already processing."},
            )

        try:
            me, limits = svc.get_me_and_limits()
            unlocked = {e["engine"] for e in me.get("engines", []) if e.get("unlocked")}
            if body.engine not in unlocked:
                raise HTTPException(status_code=403, detail={"code": "engine_locked", "message": f"Engine '{body.engine}' is locked on the current plan."})
            svc.budget.admit_generation_submission(limits)
            res = svc.client.create_clone(
                source_voice_file=body.source_voice_file,
                name=body.name,
                engine=body.engine,
                gender=body.gender,
                age=body.age,
                style=body.style,
                scenario=body.scenario,
            )
        except BudgetExceededError as err:
            _raise_for_budget(err)
        except UpstreamAPIError as err:
            _raise_for_upstream(err)

        tid = str(res["task_id"])
        status = str(res.get("status") or "processing")
        svc.record_task(
            task_id=tid,
            user_id=user.id,
            task_kind="clone",
            engine=body.engine,
            voice_id=None,
            status=status,
            input_preview=body.name,
        )
        return {"task_id": tid, "status": status, "engine": body.engine}

    @app.get("/api/elevenlabs/clone/status/{task_id}")
    def el_clone_status(task_id: str, user: AppUser = Depends(get_current_user)) -> dict[str, Any]:
        with svc.db.read_conn() as conn:
            task = conn.execute("SELECT * FROM task_ownership WHERE task_id = ?", (task_id,)).fetchone()
        if not task or (task["user_id"] != user.id and user.role != "admin"):
            raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "Task does not belong to you."})

        try:
            _, limits = svc.get_me_and_limits()
            svc.budget.admit_poll(limits)
            res = svc.client.get_clone_status(task_id)
        except BudgetExceededError as err:
            _raise_for_budget(err)
        except UpstreamAPIError as err:
            _raise_for_upstream(err)

        st = str(res.get("status") or "unknown").lower()
        vid = res.get("voice_id")
        now = time.time()

        if st == "completed" and vid:
            with svc.db.transaction() as conn:
                conn.execute(
                    "UPDATE task_ownership SET status = 'completed', voice_id = ?, updated_at = ? WHERE task_id = ?",
                    (vid, now, task_id),
                )
                conn.execute(
                    """
                    INSERT OR REPLACE INTO voice_ownership (voice_id, user_id, engine, name, source_type, deleted, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 'clone', 0, ?, ?)
                    """,
                    (vid, task["user_id"], task["engine"], task["input_preview"] or "Cloned Voice", now, now),
                )
            return {"status": "completed", "voice_id": vid, "engine": task["engine"]}

        if st in ("failed", "cancelled"):
            with svc.db.transaction() as conn:
                conn.execute(
                    "UPDATE task_ownership SET status = ?, error_message = ?, updated_at = ? WHERE task_id = ?",
                    (st, res.get("error"), now, task_id),
                )
            return {"status": st, "error": res.get("error")}

        if st in ("queued", "processing"):
            deadline = float(task["deadline_at"] or 0)
            resumable = deadline > 0 and now > deadline
            with svc.db.transaction() as conn:
                conn.execute("UPDATE task_ownership SET status = ?, updated_at = ? WHERE task_id = ?", (st, now, task_id))
            return {
                "status": st,
                "resumable": resumable,
                "suggested_poll_interval_sec": svc.budget.stagger_poll_interval(limits, max(1, svc.budget.active_upstream_jobs())),
            }

        # Unknown status is NEVER treated as success
        return {"status": "unknown", "raw_status": st, "resumable": True}

    @app.post("/api/elevenlabs/tts")
    def el_tts(body: TTSRequest, user: AppUser = Depends(get_current_user)) -> dict[str, Any]:
        # Duplicate prevention by idempotency_key
        if body.idempotency_key:
            with svc.db.read_conn() as conn:
                dup = conn.execute(
                    "SELECT task_id, status, audio_url, credits_left, engine FROM task_ownership WHERE user_id = ? AND idempotency_key = ?",
                    (user.id, body.idempotency_key),
                ).fetchone()
            if dup:
                return {
                    "task_id": dup["task_id"],
                    "status": dup["status"],
                    "direct_url": dup["audio_url"],
                    "credits_left": dup["credits_left"],
                    "engine": dup["engine"],
                    "deduplicated": True,
                }

        char_count = len(body.input)
        try:
            me, limits = svc.get_me_and_limits()
        except UpstreamAPIError as err:
            _raise_for_upstream(err)

        # Validation against live /v1/me limits & engine unlocks
        unlocked = {e["engine"] for e in me.get("engines", []) if e.get("unlocked")}
        if body.engine not in ALLOWED_ENGINES or body.engine not in unlocked:
            raise HTTPException(
                status_code=403,
                detail={"code": "engine_locked", "message": f"Engine '{body.engine}' is locked or unavailable on this plan."},
            )
        if char_count == 0 or not body.input.strip():
            raise HTTPException(status_code=400, detail={"code": "empty_input", "message": "Input text cannot be empty."})
        if char_count > limits.chars_per_generation:
            raise HTTPException(
                status_code=400,
                detail={"code": "chars_exceeded", "message": f"Text length ({char_count}) exceeds plan limit of {limits.chars_per_generation} characters."},
            )
        if body.engine == "cartesia" and contains_non_latin(body.input):
            raise HTTPException(
                status_code=400,
                detail={"code": "non_latin_text", "message": "Cartesia supports Latin-script languages only. Use 'elpro' or 'hailuo' for non-Latin scripts."},
            )
        if user.daily_char_quota is not None:
            used_today = svc.get_local_daily_chars_used(user.id)
            if used_today + char_count > user.daily_char_quota:
                raise HTTPException(
                    status_code=429,
                    detail={"code": "local_quota_exceeded", "message": "Your local daily character quota is exhausted."},
                )

        # If voice is NOT an Explore ID ('EL:'), verify ownership if not admin
        if not body.voice_id.startswith("EL:") and user.role != "admin":
            with svc.db.read_conn() as conn:
                owned = conn.execute(
                    "SELECT voice_id FROM voice_ownership WHERE voice_id = ? AND user_id = ? AND deleted = 0",
                    (body.voice_id, user.id),
                ).fetchone()
            if not owned:
                raise HTTPException(status_code=403, detail={"code": "forbidden_voice", "message": "You do not own this personal voice."})

        try:
            svc.budget.admit_generation_submission(limits)
            res = svc.client.generate_tts(
                input_text=body.input,
                voice_id=body.voice_id,
                engine=body.engine,
                speed=body.speed,
                async_mode=body.async_mode,
                advanced=body.advanced,
                stability=body.stability,
                similarity=body.similarity,
                style=body.style,
                model=body.model,
            )
        except BudgetExceededError as err:
            _raise_for_budget(err)
        except UpstreamAPIError as err:
            if err.status == 402:
                svc.invalidate_me_cache()
            _raise_for_upstream(err)

        tid = str(res["task_id"])
        credits_left = format_credits(res.get("credits_left"))
        direct_url = res.get("direct_url")
        queued = bool(res.get("queued"))
        status = "queued" if (queued or not direct_url) else "completed"

        svc.record_task(
            task_id=tid,
            user_id=user.id,
            task_kind="tts",
            engine=body.engine,
            voice_id=body.voice_id,
            status=status,
            input_preview=body.input,
            char_count=char_count,
            audio_url=direct_url,
            credits_left=credits_left,
            idempotency_key=body.idempotency_key,
        )
        if status == "completed":
            svc.invalidate_me_cache()

        return {
            "task_id": tid,
            "status": status,
            "queued": queued,
            "direct_url": direct_url,
            "credits_left": credits_left,
            "engine": body.engine,
        }

    @app.get("/api/elevenlabs/tts/result/{task_id}")
    def el_tts_result(task_id: str, user: AppUser = Depends(get_current_user)) -> dict[str, Any]:
        with svc.db.read_conn() as conn:
            task = conn.execute("SELECT * FROM task_ownership WHERE task_id = ?", (task_id,)).fetchone()
        if not task or (task["user_id"] != user.id and user.role != "admin"):
            raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "Task does not belong to you."})

        # Return cached terminal result cleanly if already completed
        if task["status"] == "completed" and task["audio_url"]:
            return {
                "task_id": task_id,
                "status": "completed",
                "audio_url": task["audio_url"],
                "credits_left": format_credits(task["credits_left"]),
            }

        now = time.time()
        deadline = float(task["deadline_at"] or 0)
        if deadline > 0 and now > deadline and task["status"] in ("queued", "processing"):
            # Bounded local polling window elapsed: report resumable (never falsely mark failed!)
            return {
                "task_id": task_id,
                "status": "processing",
                "deadline_reached": True,
                "resumable": True,
                "message": "Generation is still processing. Click 'Check again' to resume polling.",
            }

        try:
            _, limits = svc.get_me_and_limits()
            svc.budget.admit_poll(limits)
            res = svc.client.get_tts_result(task_id)
        except BudgetExceededError as err:
            _raise_for_budget(err)
        except UpstreamAPIError as err:
            _raise_for_upstream(err)

        st = str(res.get("status") or "processing").lower()
        credits_left = format_credits(res.get("credits_left"))

        if st == "completed":
            audio_url = res.get("audio_url")
            with svc.db.transaction() as conn:
                conn.execute(
                    "UPDATE task_ownership SET status = 'completed', audio_url = ?, credits_left = ?, updated_at = ? WHERE task_id = ?",
                    (audio_url, None if credits_left is None else str(credits_left), now, task_id),
                )
            svc.invalidate_me_cache()
            return {"task_id": task_id, "status": "completed", "audio_url": audio_url, "credits_left": credits_left}

        if st == "failed":
            with svc.db.transaction() as conn:
                conn.execute(
                    "UPDATE task_ownership SET status = 'failed', error_message = ?, updated_at = ? WHERE task_id = ?",
                    (res.get("error"), now, task_id),
                )
            svc.invalidate_me_cache()
            return {"task_id": task_id, "status": "failed", "error": res.get("error")}

        with svc.db.transaction() as conn:
            conn.execute("UPDATE task_ownership SET status = 'processing', updated_at = ? WHERE task_id = ?", (now, task_id))
        return {
            "task_id": task_id,
            "status": "processing",
            "resumable": True,
            "suggested_poll_interval_sec": svc.budget.stagger_poll_interval(limits, max(1, svc.budget.active_upstream_jobs())),
        }

    @app.post("/api/elevenlabs/tts/result/{task_id}/resume")
    def el_tts_resume(task_id: str, user: AppUser = Depends(get_current_user)) -> dict[str, Any]:
        """Extend local polling deadline so the user can deliberately click 'Check again'."""
        with svc.db.transaction() as conn:
            task = conn.execute("SELECT user_id FROM task_ownership WHERE task_id = ?", (task_id,)).fetchone()
            if not task or (task["user_id"] != user.id and user.role != "admin"):
                raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "Task does not belong to you."})
            conn.execute(
                "UPDATE task_ownership SET deadline_at = ?, updated_at = ? WHERE task_id = ?",
                (time.time() + cfg.poll_deadline_seconds, time.time(), task_id),
            )
        return el_tts_result(task_id, user=user)

    @app.get("/api/elevenlabs/history")
    def el_history(user: AppUser = Depends(get_current_user)) -> dict[str, Any]:
        try:
            me, _ = svc.get_me_and_limits()
            rows = svc.reconcile_history_for_user(user.id, is_admin=(user.role == "admin"))
        except BudgetExceededError as err:
            _raise_for_budget(err)
        except UpstreamAPIError as err:
            _raise_for_upstream(err)
        return {"history": rows, "history_kept": me.get("history_kept", 20)}

    @app.post("/api/elevenlabs/voices/carry")
    def el_carry(body: CarryRequest, user: AppUser = Depends(get_current_user)) -> dict[str, Any]:
        with svc.db.read_conn() as conn:
            owned = conn.execute(
                "SELECT voice_id, name FROM voice_ownership WHERE voice_id = ? AND user_id = ? AND deleted = 0",
                (body.voice, user.id),
            ).fetchone()
        if not owned and user.role != "admin":
            raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "You do not own this voice."})
        try:
            me, limits = svc.get_me_and_limits()
            unlocked = {e["engine"] for e in me.get("engines", []) if e.get("unlocked")}
            if body.target not in unlocked:
                raise HTTPException(status_code=403, detail={"code": "engine_locked", "message": f"Target engine '{body.target}' is locked."})
            svc.budget.admit_general_call(limits)
            res = svc.client.carry_voice(voice=body.voice, target=body.target)
        except BudgetExceededError as err:
            _raise_for_budget(err)
        except UpstreamAPIError as err:
            _raise_for_upstream(err)

        now = time.time()
        if res.get("status") == "ready" and res.get("voice_id"):
            with svc.db.transaction() as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO voice_ownership (voice_id, user_id, engine, name, source_type, deleted, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 'carry', 0, ?, ?)
                    """,
                    (res["voice_id"], user.id, body.target, owned["name"] if owned else "Carried Voice", now, now),
                )
        elif res.get("status") == "cloning" and res.get("tid"):
            svc.record_task(
                task_id=str(res["tid"]),
                user_id=user.id,
                task_kind="clone",
                engine=body.target,
                voice_id=None,
                status="cloning",
                input_preview=owned["name"] if owned else "Carried Voice",
            )
        return res

    @app.post("/api/elevenlabs/voices/rename")
    def el_rename_voice(body: RenameVoiceRequest, user: AppUser = Depends(get_current_user)) -> dict[str, Any]:
        with svc.db.read_conn() as conn:
            owned = conn.execute(
                "SELECT voice_id FROM voice_ownership WHERE voice_id = ? AND user_id = ? AND deleted = 0",
                (body.voice_id, user.id),
            ).fetchone()
        if not owned and user.role != "admin":
            raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "You do not own this voice."})
        try:
            _, limits = svc.get_me_and_limits()
            svc.budget.admit_general_call(limits)
            res = svc.client.rename_voice(voice_id=body.voice_id, name=body.name, engine=body.engine)
        except BudgetExceededError as err:
            _raise_for_budget(err)
        except UpstreamAPIError as err:
            _raise_for_upstream(err)
        with svc.db.transaction() as conn:
            conn.execute(
                "UPDATE voice_ownership SET name = ?, updated_at = ? WHERE voice_id = ?",
                (body.name, time.time(), body.voice_id),
            )
        return res

    @app.delete("/api/elevenlabs/voices/{voice_id:path}")
    def el_delete_voice(
        voice_id: str,
        confirm: bool = Query(default=False),
        user: AppUser = Depends(get_current_user),
    ) -> dict[str, Any]:
        if not confirm:
            raise HTTPException(
                status_code=400,
                detail={"code": "confirmation_required", "message": "Pass ?confirm=true to permanently delete a cloned voice."},
            )
        with svc.db.read_conn() as conn:
            owned = conn.execute(
                "SELECT voice_id FROM voice_ownership WHERE voice_id = ? AND user_id = ? AND deleted = 0",
                (voice_id, user.id),
            ).fetchone()
        if not owned and user.role != "admin":
            raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "You do not own this voice."})
        try:
            _, limits = svc.get_me_and_limits()
            svc.budget.admit_general_call(limits)
            res = svc.client.delete_voice(voice_id)
        except BudgetExceededError as err:
            _raise_for_budget(err)
        except UpstreamAPIError as err:
            _raise_for_upstream(err)
        with svc.db.transaction() as conn:
            conn.execute("UPDATE voice_ownership SET deleted = 1, updated_at = ? WHERE voice_id = ?", (time.time(), voice_id))
        return res

    # ------------------------------------------------------------------
    # Multi-Channel Master Template & Muse.ai Handoff Routes
    # ------------------------------------------------------------------

    @app.get("/api/master/presets")
    def master_presets(user: AppUser = Depends(get_current_user)) -> dict[str, Any]:
        _ = user
        return {
            "gui_presets": GUI_PRESETS,
            "intro_styles": INTRO_STYLES,
            "voice_style_presets": VOICE_STYLE_PRESETS,
            "slot_max_chars": SLOT_MAX_CHARS,
        }

    @app.post("/api/channels")
    def api_create_channel(body: ChannelCreateRequest, user: AppUser = Depends(get_current_user)) -> dict[str, Any]:
        return register_channel(
            svc.db,
            user_id=user.id,
            channel_name=body.channel_name,
            logo_ref=body.logo_ref,
            charactersheet_ref=body.charactersheet_ref,
            music_api_config=body.music_api,
            sfx_api_config=body.sfx_api,
            voice_style_prompt=body.voice_style_prompt,
            voice_id=body.voice_id,
            engine=body.engine,
        )

    @app.get("/api/channels")
    def api_list_channels(user: AppUser = Depends(get_current_user)) -> dict[str, Any]:
        return {"channels": list_user_channels(svc.db, user.id, is_admin=(user.role == "admin"))}

    @app.post("/api/channels/{channel_id}/bind-voice")
    def api_bind_channel_voice(
        channel_id: str,
        body: BindChannelVoiceRequest,
        user: AppUser = Depends(get_current_user),
    ) -> dict[str, Any]:
        if not body.voice_id.startswith("EL:") and user.role != "admin":
            with svc.db.read_conn() as conn:
                owned = conn.execute(
                    "SELECT voice_id FROM voice_ownership WHERE voice_id = ? AND user_id = ? AND deleted = 0",
                    (body.voice_id, user.id),
                ).fetchone()
            if not owned:
                raise HTTPException(status_code=403, detail={"code": "forbidden_voice", "message": "Clone or select your own voice first."})
        return bind_channel_voice(
            svc.db,
            channel_id=channel_id,
            user_id=user.id,
            is_admin=(user.role == "admin"),
            voice_id=body.voice_id,
            engine=body.engine,
            voice_style_prompt=body.voice_style_prompt,
        )

    @app.post("/api/channels/{channel_id}/episodes/plan")
    def api_plan_episode(
        channel_id: str,
        body: EpisodePlanRequest,
        user: AppUser = Depends(get_current_user),
    ) -> dict[str, Any]:
        return plan_unique_episode(
            svc.db,
            channel_id=channel_id,
            user_id=user.id,
            is_admin=(user.role == "admin"),
            title=body.title,
            pose_count=body.pose_count,
            pose_duration_sec=body.pose_duration_sec,
        )

    @app.get("/api/episodes/{episode_id}/muse-handoff")
    def api_muse_handoff(episode_id: str, user: AppUser = Depends(get_current_user)) -> dict[str, Any]:
        return get_episode_blueprint(svc.db, episode_id, user.id, is_admin=(user.role == "admin"))

    return app


app = create_app()
