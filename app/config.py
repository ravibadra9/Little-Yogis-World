"""Server-only configuration loader.

Reads secrets exclusively from environment variables (or local .env in dev)
and never prints or exposes secret values to client responses or logs.
"""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)


def normalize_base_url(raw_url: str | None) -> str:
    """Validate and normalize ELEVENLABSOFFICIAL_BASE_URL without adding/removing www."""
    value = (raw_url or "https://elevenlabsofficial.com").strip()
    if value.endswith("/"):
        value = value.rstrip("/")
    if not value.startswith("https://") and not value.startswith("http://"):
        raise ValueError("ELEVENLABSOFFICIAL_BASE_URL must include http:// or https:// scheme")
    return value


@dataclass(frozen=True)
class Settings:
    elevenlabs_base_url: str
    elevenlabs_api_key: str
    session_secret: str
    db_path: Path
    cookie_secure: bool
    request_timeout_connect: float = 10.0
    request_timeout_read: float = 180.0
    poll_deadline_seconds: float = 180.0
    me_cache_ttl_seconds: float = 30.0
    library_cache_ttl_seconds: float = 120.0
    user_agent: str = "LittleYogisMasterEngine/1.0"

    def has_api_key(self) -> bool:
        return bool(self.elevenlabs_api_key and self.elevenlabs_api_key.strip())


def load_settings() -> Settings:
    db_raw = os.environ.get("APP_DB_PATH", "").strip()
    db_path = Path(db_raw) if db_raw else (BASE_DIR / "data" / "little_yogis_studio.db")
    db_path.parent.mkdir(parents=True, exist_ok=True)

    sec = os.environ.get("APP_SESSION_SECRET", "").strip()
    if not sec:
        sec = secrets.token_hex(32)

    return Settings(
        elevenlabs_base_url=normalize_base_url(os.environ.get("ELEVENLABSOFFICIAL_BASE_URL")),
        elevenlabs_api_key=os.environ.get("ELEVENLABSOFFICIAL_API_KEY", "").strip(),
        session_secret=sec,
        db_path=db_path,
        cookie_secure=os.environ.get("APP_COOKIE_SECURE", "false").lower() in ("1", "true", "yes"),
    )
