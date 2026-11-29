"""Append-only audit log. Rows are only inserted, never updated or deleted."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def record(conn: sqlite3.Connection, actor_id: str, action: str, case_id: int | None, detail: dict) -> None:
    conn.execute(
        "INSERT INTO audit (ts, actor_id, action, case_id, detail) VALUES (?, ?, ?, ?, ?)",
        (now_iso(), actor_id, action, case_id, json.dumps(detail, sort_keys=True)),
    )
