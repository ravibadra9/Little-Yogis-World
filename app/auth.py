"""Multi-user / multi-channel authentication & strict local ownership helpers."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
import uuid
from dataclasses import dataclass
from typing import Optional

from fastapi import Cookie, Depends, Header, HTTPException

from app.db import Database


@dataclass(frozen=True)
class AppUser:
    id: str
    email: str
    role: str
    daily_char_quota: Optional[int] = None


def hash_password(password: str, salt: Optional[str] = None) -> str:
    salt_hex = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 120_000).hex()
    return f"{salt_hex}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, digest_hex = stored.split("$", 1)
    except ValueError:
        return False
    check = hash_password(password, salt=salt_hex)
    return hmac.compare_digest(check, f"{salt_hex}${digest_hex}")


def hash_token(raw_token: str, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), raw_token.encode("utf-8"), hashlib.sha256).hexdigest()


def create_user(db: Database, email: str, password: str, role: str = "user", daily_char_quota: Optional[int] = None) -> AppUser:
    email_norm = email.strip().lower()
    if not email_norm or "@" not in email_norm:
        raise HTTPException(status_code=400, detail="Valid email is required.")
    if len(password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")
    uid = f"usr_{uuid.uuid4().hex[:12]}"
    now = time.time()
    pw_hash = hash_password(password)
    with db.transaction() as conn:
        exists = conn.execute("SELECT id FROM users WHERE email = ?", (email_norm,)).fetchone()
        if exists:
            raise HTTPException(status_code=409, detail="Email is already registered.")
        conn.execute(
            "INSERT INTO users (id, email, password_hash, role, daily_char_quota, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (uid, email_norm, pw_hash, role, daily_char_quota, now),
        )
    return AppUser(id=uid, email=email_norm, role=role, daily_char_quota=daily_char_quota)


def authenticate_user(db: Database, email: str, password: str) -> Optional[AppUser]:
    email_norm = email.strip().lower()
    with db.read_conn() as conn:
        row = conn.execute(
            "SELECT id, email, password_hash, role, daily_char_quota FROM users WHERE email = ?",
            (email_norm,),
        ).fetchone()
    if not row or not verify_password(password, row["password_hash"]):
        return None
    return AppUser(id=row["id"], email=row["email"], role=row["role"], daily_char_quota=row["daily_char_quota"])


def issue_session_token(db: Database, user_id: str, session_secret: str, ttl_seconds: int = 86400 * 7) -> str:
    raw = f"lyw_{secrets.token_urlsafe(32)}"
    thash = hash_token(raw, session_secret)
    now = time.time()
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (thash, user_id, now + ttl_seconds, now),
        )
    return raw


def resolve_user_from_token(db: Database, raw_token: str, session_secret: str) -> Optional[AppUser]:
    if not raw_token:
        return None
    thash = hash_token(raw_token, session_secret)
    now = time.time()
    with db.read_conn() as conn:
        row = conn.execute(
            """
            SELECT u.id, u.email, u.role, u.daily_char_quota, s.expires_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ?
            """,
            (thash,),
        ).fetchone()
    if not row or float(row["expires_at"]) < now:
        return None
    return AppUser(id=row["id"], email=row["email"], role=row["role"], daily_char_quota=row["daily_char_quota"])


def revoke_session_token(db: Database, raw_token: str, session_secret: str) -> None:
    if not raw_token:
        return
    thash = hash_token(raw_token, session_secret)
    with db.transaction() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (thash,))
