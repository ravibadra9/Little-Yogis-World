"""Central shared admission, rate-limit, poll-budget, and concurrency coordinator.

Reads live limits from GET /v1/me rather than hardcoding them, and reserves
poll capacity for in-flight async jobs across all local users/processes.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Optional

from app.db import Database


@dataclass(frozen=True)
class LiveLimits:
    rate_limit_per_min: int = 60
    poll_limit_per_min: int = 60
    concurrent_jobs: int = 4
    chars_per_generation: int = 50000
    history_kept: int = 20

    @classmethod
    def from_me_payload(cls, data: dict) -> "LiveLimits":
        def _pos_int(key: str, default: int) -> int:
            raw = data.get(key)
            if isinstance(raw, int) and raw > 0:
                return raw
            return default

        return cls(
            rate_limit_per_min=_pos_int("rate_limit_per_min", 60),
            poll_limit_per_min=_pos_int("poll_limit_per_min", _pos_int("rate_limit_per_min", 60)),
            concurrent_jobs=_pos_int("concurrent_jobs", 4),
            chars_per_generation=_pos_int("chars_per_generation", 50000),
            history_kept=_pos_int("history_kept", 20),
        )


class BudgetExceededError(Exception):
    """Raised when shared upstream capacity or local concurrency prevents immediate admission."""

    def __init__(self, code: str, message: str, retry_after: int = 3):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retry_after = max(1, int(retry_after))


class SharedRateBudget:
    """SQLite-coordinated account-wide request & poll budget across processes."""

    def __init__(self, db: Database):
        self.db = db

    def active_upstream_jobs(self) -> int:
        with self.db.read_conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM task_ownership WHERE status IN ('queued', 'processing', 'cloning')"
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def _consume_bucket(self, bucket_key: str, limit: int, reserve: int = 0) -> None:
        now = time.time()
        effective_limit = max(1, limit - max(0, reserve))
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT window_start, count FROM rate_windows WHERE bucket_key = ?",
                (bucket_key,),
            ).fetchone()
            if row is None or (now - float(row["window_start"])) >= 60.0:
                conn.execute(
                    "INSERT OR REPLACE INTO rate_windows (bucket_key, window_start, count) VALUES (?, ?, 1)",
                    (bucket_key, now),
                )
                return

            cnt = int(row["count"])
            if cnt >= effective_limit:
                retry_after = max(1, math.ceil(60.0 - (now - float(row["window_start"]))))
                raise BudgetExceededError(
                    code="rate_limit",
                    message=f"Shared request budget ({bucket_key}) reached; try again in {retry_after}s.",
                    retry_after=retry_after,
                )
            conn.execute(
                "UPDATE rate_windows SET count = count + 1 WHERE bucket_key = ?",
                (bucket_key,),
            )

    def admit_poll(self, limits: LiveLimits) -> None:
        """Reserve a slot inside the poll budget (or shared rate budget when poll_limit isn't separate)."""
        self._consume_bucket("poll", limits.poll_limit_per_min, reserve=0)

    def admit_general_call(self, limits: LiveLimits, active_jobs_count: Optional[int] = None) -> None:
        """Admit a non-poll call while reserving capacity if active jobs need polling."""
        active = self.active_upstream_jobs() if active_jobs_count is None else active_jobs_count
        # Reserve up to 15% of general RPM only when poll_limit shares pressure with active jobs
        reserve = min(max(0, limits.rate_limit_per_min // 4), active * 2) if limits.poll_limit_per_min == limits.rate_limit_per_min else 0
        self._consume_bucket("general", limits.rate_limit_per_min, reserve=reserve)

    def admit_generation_submission(self, limits: LiveLimits) -> None:
        """Check both shared concurrent_jobs cap and shared rate budget before starting TTS/clone."""
        active = self.active_upstream_jobs()
        if active >= limits.concurrent_jobs:
            raise BudgetExceededError(
                code="concurrent_limit",
                message=f"All {limits.concurrent_jobs} shared generation slots are active. Wait a few seconds and retry.",
                retry_after=3,
            )
        self.admit_general_call(limits, active_jobs_count=active)

    def stagger_poll_interval(self, limits: LiveLimits, active_jobs: int) -> float:
        """Calculate safe poll interval >= 2.5s so concurrent active polls stay below poll_limit_per_min."""
        jobs = max(1, active_jobs)
        # Target at most 75% of poll_limit_per_min across all active jobs
        safe_rpm = max(4.0, limits.poll_limit_per_min * 0.75)
        per_job_interval = (60.0 * jobs) / safe_rpm
        return round(max(2.5, per_job_interval), 2)
