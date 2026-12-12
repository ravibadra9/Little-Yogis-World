"""Central server-side client for ElevenLabsOfficial Developer API (/v1/*).

Handles authentication headers, request budgets, timeouts, edge-block detection,
retry safety (GET-only retries, never blind POST retries after timeout), and
strict validation matching the OpenAPI v3 specification.
"""

from __future__ import annotations

import logging
import random
import re
import time
import urllib.parse
from dataclasses import dataclass
from typing import Any, BinaryIO, Optional

import httpx

from app.config import Settings

logger = logging.getLogger("little_yogis.elevenlabs")

ALLOWED_ENGINES = ("el", "elpro", "hailuo", "cartesia")
ALLOWED_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".opus", ".flac", ".aac"}
MAX_UPLOAD_BYTES = 100 * 1024 * 1024  # 100 MB

# Ranges commonly considered non-Latin scripts (Devanagari, Arabic/Urdu, Cyrillic, CJK, etc.)
_NON_LATIN_RE = re.compile(
    r"[\u0400-\u052F\u0590-\u05FF\u0600-\u06FF\u0750-\u077F\u0900-\u0D7F"
    r"\u0E00-\u0EFF\u1100-\u11FF\u3040-\u30FF\u3400-\u9FFF\uAC00-\uD7AF]"
)


def is_unlimited_credits(val: Any) -> bool:
    return isinstance(val, str) and val.strip().lower() == "unlimited"


def format_credits(val: Any) -> int | str | None:
    if val is None:
        return None
    if is_unlimited_credits(val):
        return "unlimited"
    if isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, str) and val.strip().isdigit():
        return int(val.strip())
    return str(val)


def contains_non_latin(text: str) -> bool:
    return bool(_NON_LATIN_RE.search(text or ""))


def redact_headers(headers: dict[str, str]) -> dict[str, str]:
    clean: dict[str, str] = {}
    for k, v in headers.items():
        if k.lower() in ("authorization", "x-api-key", "cookie", "set-cookie"):
            clean[k] = "[REDACTED]"
        else:
            clean[k] = v
    return clean


@dataclass
class UpstreamAPIError(Exception):
    """Safe normalized error returned to internal services & API routes."""

    status: int
    code: str
    message: str
    retryable: bool = False
    upstream_status: Optional[int] = None
    retry_after: Optional[int] = None
    cf_ray: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "status": self.status,
            "code": self.code,
            "message": self.message,
            "retryable": self.retryable,
        }
        if self.retry_after is not None:
            out["retry_after"] = self.retry_after
        if self.cf_ray:
            out["cf_ray"] = self.cf_ray
        return out


class ElevenLabsClient:
    """Single reusable HTTP client wrapping all documented ElevenLabsOfficial /v1 endpoints."""

    def __init__(
        self,
        settings: Settings,
        transport: Optional[httpx.BaseTransport] = None,
        sleep_fn=time.sleep,
        rand_fn=random.random,
    ):
        self.settings = settings
        self._sleep = sleep_fn
        self._rand = rand_fn
        timeout = httpx.Timeout(
            connect=settings.request_timeout_connect,
            read=settings.request_timeout_read,
            write=settings.request_timeout_read,
            pool=settings.request_timeout_connect,
        )
        # Never auto-follow redirects so Authorization headers cannot leak or POST turn into GET
        self._http = httpx.Client(
            base_url=settings.elevenlabs_base_url,
            timeout=timeout,
            follow_redirects=False,
            transport=transport,
        )

    def close(self) -> None:
        self._http.close()

    def _default_headers(self) -> dict[str, str]:
        if not self.settings.has_api_key():
            raise UpstreamAPIError(
                status=503,
                code="api_key_unconfigured",
                message="Speech API key is not configured on the server.",
                retryable=False,
            )
        return {
            "Authorization": f"Bearer {self.settings.elevenlabs_api_key}",
            "User-Agent": self.settings.user_agent,
            "Accept": "application/json",
        }

    def _compute_backoff(self, attempt: int, retry_after: Optional[int] = None) -> float:
        if retry_after is not None and retry_after > 0:
            jitter = self._rand() * 0.4
            return min(15.0, float(retry_after) + jitter)
        base = min(6.0, 0.5 * (2 ** attempt))
        return base + self._rand() * 0.35

    @staticmethod
    def _parse_retry_after(resp: httpx.Response, data: Optional[dict[str, Any]]) -> Optional[int]:
        if data and isinstance(data.get("retry_after"), (int, float)):
            return max(1, int(data["retry_after"]))
        hdr = resp.headers.get("Retry-After")
        if hdr and hdr.strip().isdigit():
            return max(1, int(hdr.strip()))
        return None

    def _classify_response(self, resp: httpx.Response) -> Any:
        content_type = (resp.headers.get("content-type") or "").lower()
        body_text = resp.text or ""
        try:
            data = resp.json() if body_text.strip() else {}
            is_json = isinstance(data, dict)
        except Exception:
            data = None
            is_json = False

        if 300 <= resp.status_code < 400:
            raise UpstreamAPIError(
                status=502,
                code="upstream_redirect_blocked",
                message="Speech API base URL redirected unexpectedly; check ELEVENLABSOFFICIAL_BASE_URL.",
                retryable=False,
                upstream_status=resp.status_code,
            )

        # Edge block: non-JSON response on an error (e.g., Cloudflare 1010 text or HTML block page)
        if not is_json:
            cf_ray = resp.headers.get("cf-ray") or resp.headers.get("CF-Ray")
            logger.warning(
                "ElevenLabs edge/non-JSON response: status=%s content_type=%s cf_ray=%s snippet=%r",
                resp.status_code,
                content_type,
                cf_ray,
                body_text[:200],
            )
            ray_note = f" Support reference (cf-ray): {cf_ray}." if cf_ray else ""
            raise UpstreamAPIError(
                status=503,
                code="edge_blocked",
                message=f"API temporarily unreachable from this server.{ray_note}",
                retryable=True,
                upstream_status=resp.status_code,
                cf_ray=cf_ray,
            )

        if 200 <= resp.status_code < 300:
            return data

        err_msg = str(data.get("error") or f"Upstream request failed ({resp.status_code})")
        retry_after = self._parse_retry_after(resp, data)
        sc = resp.status_code

        if sc == 400:
            raise UpstreamAPIError(400, "invalid_request", err_msg, retryable=False, upstream_status=sc)
        if sc == 401:
            raise UpstreamAPIError(
                502,
                "upstream_auth_error",
                "Speech API authentication is missing, invalid, or revoked on the server.",
                retryable=False,
                upstream_status=sc,
            )
        if sc == 402:
            raise UpstreamAPIError(402, "insufficient_credits", err_msg, retryable=False, upstream_status=sc)
        if sc == 403:
            raise UpstreamAPIError(403, "plan_or_account_restricted", err_msg, retryable=False, upstream_status=sc)
        if sc == 404:
            raise UpstreamAPIError(404, "not_found", err_msg, retryable=False, upstream_status=sc)
        if sc == 409:
            raise UpstreamAPIError(409, "sample_unavailable", err_msg, retryable=False, upstream_status=sc)
        if sc == 413:
            raise UpstreamAPIError(413, "payload_too_large", err_msg, retryable=False, upstream_status=sc)
        if sc == 429:
            code = str(data.get("code") or "rate_limit")
            raise UpstreamAPIError(
                429,
                code,
                err_msg,
                retryable=True,
                upstream_status=sc,
                retry_after=retry_after or 3,
            )
        if sc in (502, 503):
            code = str(data.get("code") or "engine_unavailable")
            raise UpstreamAPIError(
                sc,
                code,
                err_msg,
                retryable=True,
                upstream_status=sc,
                retry_after=retry_after,
            )
        raise UpstreamAPIError(502, "upstream_error", err_msg, retryable=False, upstream_status=sc)

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[dict[str, Any]] = None,
        json_body: Optional[dict[str, Any]] = None,
        files: Optional[dict[str, Any]] = None,
        max_attempts_get: int = 3,
        max_elapsed_seconds: float = 25.0,
    ) -> dict[str, Any]:
        is_idempotent_get = method.upper() == "GET"
        max_attempts = max_attempts_get if is_idempotent_get else 3  # Edge non-JSON allows max 2 retries (=3 attempts)
        started_at = time.monotonic()

        for attempt in range(max_attempts):
            headers = self._default_headers()
            try:
                resp = self._http.request(
                    method=method,
                    url=path,
                    headers=headers,
                    params=params,
                    json=json_body,
                    files=files,
                )
            except httpx.TimeoutException:
                # Never retry non-GET after timeout: the upstream request may already be executing/billed.
                if not is_idempotent_get:
                    raise UpstreamAPIError(
                        status=504,
                        code="uncertain_delivery",
                        message="Request timed out with uncertain delivery; reconcile status/history before resubmitting.",
                        retryable=False,
                    )
                if attempt + 1 >= max_attempts or (time.monotonic() - started_at) >= max_elapsed_seconds:
                    raise UpstreamAPIError(
                        status=504,
                        code="upstream_timeout",
                        message="Speech API request timed out.",
                        retryable=True,
                    )
                self._sleep(self._compute_backoff(attempt))
                continue
            except httpx.HTTPError as exc:
                logger.warning("Upstream network failure on %s %s: %s", method, path, type(exc).__name__)
                if not is_idempotent_get:
                    raise UpstreamAPIError(
                        status=503,
                        code="uncertain_delivery",
                        message="Network interruption during state-changing request; verify status/history before resubmitting.",
                        retryable=False,
                    )
                if attempt + 1 >= max_attempts or (time.monotonic() - started_at) >= max_elapsed_seconds:
                    raise UpstreamAPIError(
                        status=503,
                        code="network_error",
                        message="Unable to reach speech API.",
                        retryable=True,
                    )
                self._sleep(self._compute_backoff(attempt))
                continue

            try:
                return self._classify_response(resp)
            except UpstreamAPIError as err:
                # Retry rules:
                # 1) Non-JSON Cloudflare/edge block: retry at most twice regardless of method?
                #    Only if edge blocked BEFORE reaching app (403/503 non-JSON -> never reached upstream API).
                if err.code == "edge_blocked" and attempt < 2 and (time.monotonic() - started_at) < max_elapsed_seconds:
                    self._sleep(self._compute_backoff(attempt))
                    continue
                # 2) Idempotent GET retries on 429, 502, 503
                if is_idempotent_get and err.retryable and (attempt + 1) < max_attempts and (time.monotonic() - started_at) < max_elapsed_seconds:
                    self._sleep(self._compute_backoff(attempt, err.retry_after))
                    continue
                raise

        raise UpstreamAPIError(503, "retry_exhausted", "Speech API unavailable after bounded retries.", retryable=True)

    # ------------------------------------------------------------------
    # Documented /v1 endpoints
    # ------------------------------------------------------------------

    def get_me(self) -> dict[str, Any]:
        return self._request("GET", "/v1/me")

    def get_library(
        self,
        *,
        q: str = "",
        lang: str = "",
        gender: str = "",
        age: str = "",
        category: str = "",
        page: int = 1,
        per: int = 50,
    ) -> dict[str, Any]:
        per = max(1, min(100, int(per)))
        page = max(1, int(page))
        params = {
            "q": q,
            "lang": lang,
            "gender": gender,
            "age": age,
            "category": category,
            "page": page,
            "per": per,
        }
        return self._request("GET", "/v1/library", params=params)

    def list_voices(self, voice_type: str = "my_all") -> dict[str, Any]:
        return self._request("GET", "/v1/voices", params={"type": voice_type})

    def upload_sample(self, file_obj: BinaryIO, filename: str, content_type: str) -> dict[str, Any]:
        return self._request(
            "POST",
            "/v1/upload",
            files={"file": (filename, file_obj, content_type)},
        )

    def create_clone(
        self,
        *,
        source_voice_file: str,
        name: str,
        engine: str = "el",
        gender: Optional[str] = None,
        age: Optional[str] = None,
        style: Optional[str] = None,
        scenario: Optional[str] = None,
    ) -> dict[str, Any]:
        if engine not in ALLOWED_ENGINES:
            raise UpstreamAPIError(400, "invalid_engine", f"Unsupported engine '{engine}'.")
        payload: dict[str, Any] = {
            "source_voice_file": source_voice_file,
            "name": name,
            "engine": engine,
        }
        for k, v in (("gender", gender), ("age", age), ("style", style), ("scenario", scenario)):
            if v:
                payload[k] = v
        return self._request("POST", "/v1/clone", json_body=payload)

    def get_clone_status(self, task_id: str) -> dict[str, Any]:
        tid = urllib.parse.quote(task_id, safe="")
        return self._request("GET", f"/v1/clone/status/{tid}")

    def generate_tts(
        self,
        *,
        input_text: str,
        voice_id: str,
        engine: str = "el",
        speed: Optional[float] = None,
        async_mode: bool = False,
        advanced: Optional[int] = None,
        stability: Optional[float] = None,
        similarity: Optional[float] = None,
        style: Optional[float] = None,
        model: Optional[str] = None,
    ) -> dict[str, Any]:
        if engine not in ALLOWED_ENGINES:
            raise UpstreamAPIError(400, "invalid_engine", f"Unsupported engine '{engine}'.")
        if not input_text or not input_text.strip():
            raise UpstreamAPIError(400, "empty_input", "Input text must not be empty.")
        if engine == "cartesia" and contains_non_latin(input_text):
            raise UpstreamAPIError(
                400,
                "non_latin_text",
                "Cartesia supports Latin-script text only. Switch to Eleven Pro or Hailuo for Hindi/Urdu/Arabic script.",
            )

        payload: dict[str, Any] = {
            "input": input_text,
            "voice_id": voice_id,  # preserved byte-for-byte
            "engine": engine,
        }
        if async_mode:
            payload["async"] = True
        if speed is not None and engine != "cartesia":
            if not (0.5 <= float(speed) <= 2.0):
                raise UpstreamAPIError(400, "invalid_speed", "Speed must be between 0.5 and 2.0.")
            payload["speed"] = float(speed)

        if advanced == 1:
            if engine not in ("elpro", "hailuo", "cartesia"):
                raise UpstreamAPIError(
                    400,
                    "unsupported_advanced",
                    "Advanced voice controls are only documented for elpro, hailuo, and cartesia.",
                )
            payload["advanced"] = 1
            for name, val in (("stability", stability), ("similarity", similarity), ("style", style)):
                if val is not None:
                    if not (0.0 <= float(val) <= 1.0):
                        raise UpstreamAPIError(400, "invalid_param", f"{name} must be between 0 and 1.")
                    payload[name] = float(val)
            if model is not None:
                if engine != "elpro":
                    raise UpstreamAPIError(400, "unsupported_model", "The 'model' parameter is supported on Eleven Pro (elpro) only.")
                payload["model"] = model

        return self._request("POST", "/v1/tts", json_body=payload)

    def get_tts_result(self, task_id: str) -> dict[str, Any]:
        tid = urllib.parse.quote(task_id, safe="")
        return self._request("GET", f"/v1/tts/result/{tid}")

    def get_history(self) -> dict[str, Any]:
        return self._request("GET", "/v1/history")

    def carry_voice(self, *, voice: str, target: str) -> dict[str, Any]:
        if target not in ALLOWED_ENGINES:
            raise UpstreamAPIError(400, "invalid_engine", f"Unsupported target engine '{target}'.")
        return self._request("POST", "/v1/carry", json_body={"voice": voice, "target": target})

    def rename_voice(self, *, voice_id: str, name: str, engine: str = "el") -> dict[str, Any]:
        if engine not in ALLOWED_ENGINES:
            raise UpstreamAPIError(400, "invalid_engine", f"Unsupported engine '{engine}'.")
        if not name or len(name) > 60:
            raise UpstreamAPIError(400, "invalid_name", "Voice name must be 1..60 characters.")
        return self._request("POST", "/v1/voices/rename", json_body={"voice_id": voice_id, "name": name, "engine": engine})

    def delete_voice(self, voice_id: str) -> dict[str, Any]:
        encoded_id = urllib.parse.quote(voice_id, safe="")
        return self._request("DELETE", f"/v1/voices/{encoded_id}")
