"""SQLite persistence layer for ownership records, budgets, caches, and channel ledgers."""

from __future__ import annotations

import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


class Database:
    """Thread-safe SQLite database wrapper with atomic transactional helpers."""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    @contextmanager
    def read_conn(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = self._connect()
            try:
                yield conn
            finally:
                conn.close()

    def init_schema(self) -> None:
        with self.transaction() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user',
                    daily_char_quota INTEGER DEFAULT NULL,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    expires_at REAL NOT NULL,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS upload_records (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    r2_url TEXT UNIQUE NOT NULL,
                    filename TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    mime_type TEXT NOT NULL,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS voice_ownership (
                    voice_id TEXT NOT NULL,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    engine TEXT NOT NULL,
                    name TEXT NOT NULL,
                    source_type TEXT NOT NULL DEFAULT 'clone',
                    deleted INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    PRIMARY KEY (voice_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS task_ownership (
                    task_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    task_kind TEXT NOT NULL,
                    engine TEXT NOT NULL,
                    voice_id TEXT,
                    status TEXT NOT NULL,
                    input_preview TEXT,
                    char_count INTEGER NOT NULL DEFAULT 0,
                    audio_url TEXT,
                    credits_left TEXT,
                    error_message TEXT,
                    idempotency_key TEXT,
                    deadline_at REAL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_task_user_kind
                    ON task_ownership (user_id, task_kind, status);
                CREATE INDEX IF NOT EXISTS idx_task_idem
                    ON task_ownership (user_id, idempotency_key);

                CREATE TABLE IF NOT EXISTS channels (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    channel_name TEXT NOT NULL,
                    logo_ref TEXT NOT NULL,
                    charactersheet_ref TEXT NOT NULL,
                    music_api_json TEXT NOT NULL,
                    sfx_api_json TEXT NOT NULL,
                    voice_style_prompt TEXT NOT NULL,
                    voice_id TEXT,
                    engine TEXT NOT NULL DEFAULT 'elpro',
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS episode_ledger (
                    id TEXT PRIMARY KEY,
                    channel_id TEXT NOT NULL REFERENCES channels(id) ON DELETE CASCADE,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    episode_number INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    gui_preset_id TEXT NOT NULL,
                    intro_style_id TEXT NOT NULL,
                    dialogue_signature TEXT NOT NULL,
                    pose_sequence_json TEXT NOT NULL,
                    blueprint_json TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    UNIQUE (channel_id, episode_number),
                    UNIQUE (channel_id, gui_preset_id)
                );

                CREATE TABLE IF NOT EXISTS rate_windows (
                    bucket_key TEXT PRIMARY KEY,
                    window_start REAL NOT NULL,
                    count INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS cache_store (
                    cache_key TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    expires_at REAL NOT NULL
                );
                """
            )

    def cleanup_expired_caches(self) -> None:
        now = time.time()
        with self.transaction() as conn:
            conn.execute("DELETE FROM cache_store WHERE expires_at < ?", (now,))
            conn.execute("DELETE FROM sessions WHERE expires_at < ?", (now,))
