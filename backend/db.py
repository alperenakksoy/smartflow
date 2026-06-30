"""
backend/db.py
=============
All reads/writes to the `complaints_queue` bridge table live here.
This is the single source of truth for the queue schema so the API
routes, the classify worker, and the route worker never drift apart.

Table is created by setup_db.py (run once at startup - see main.py).
"""

import os
import sqlite3
import json
from datetime import datetime, timezone
from typing import Any, Optional

# Resolved once, used by every connection in this process.
# Override via env var when running in Docker (see docker-compose.yml).
DB_PATH = os.getenv(
    "BACKEND_DB_PATH",
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "case_management.db"),
)


def get_conn() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def enqueue_complaint(complaint_id: str, narrative: str, source: str = "api") -> bool:
    """
    Insert a new complaint as PENDING. Returns False (no-op) if the
    complaint_id already exists - keeps the CSV poller idempotent across
    repeated polls of the same source file.
    """
    con = get_conn()
    try:
        con.execute(
            """
            INSERT INTO complaints_queue (complaint_id, narrative, source, status, created_at, updated_at)
            VALUES (?, ?, ?, 'PENDING', ?, ?)
            """,
            (str(complaint_id), narrative, source, _now(), _now()),
        )
        con.commit()
        return True
    except sqlite3.IntegrityError:
        # complaint_id already queued (UNIQUE constraint) - safe to ignore.
        return False
    finally:
        con.close()


def get_by_status(status: str, limit: int = 5) -> list[dict]:
    con = get_conn()
    try:
        rows = con.execute(
            """
            SELECT * FROM complaints_queue
            WHERE status = ?
            ORDER BY created_at ASC
            LIMIT ?
            """,
            (status, limit),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        con.close()


def get_one(complaint_id: str) -> Optional[dict]:
    con = get_conn()
    try:
        row = con.execute(
            "SELECT * FROM complaints_queue WHERE complaint_id = ?", (str(complaint_id),)
        ).fetchone()
        return dict(row) if row else None
    finally:
        con.close()


def update_status(
    complaint_id: str,
    status: str,
    llm_output: Optional[dict] = None,
    rpa_result: Optional[dict] = None,
    error_message: Optional[str] = None,
) -> None:
    con = get_conn()
    try:
        con.execute(
            """
            UPDATE complaints_queue
            SET status = ?,
                llm_output = COALESCE(?, llm_output),
                rpa_result = COALESCE(?, rpa_result),
                error_message = ?,
                updated_at = ?
            WHERE complaint_id = ?
            """,
            (
                status,
                json.dumps(llm_output) if llm_output is not None else None,
                json.dumps(rpa_result) if rpa_result is not None else None,
                error_message,
                _now(),
                str(complaint_id),
            ),
        )
        con.commit()
    finally:
        con.close()


def queue_stats() -> dict[str, int]:
    con = get_conn()
    try:
        rows = con.execute(
            "SELECT status, COUNT(*) as n FROM complaints_queue GROUP BY status"
        ).fetchall()
        return {r["status"]: r["n"] for r in rows}
    finally:
        con.close()


def recent(limit: int = 20) -> list[dict]:
    con = get_conn()
    try:
        rows = con.execute(
            "SELECT * FROM complaints_queue ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        con.close()
