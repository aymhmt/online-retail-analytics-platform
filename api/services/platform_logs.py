from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PLATFORM_LOGS_PATH = Path(
    os.getenv(
        "RETAIL_PLATFORM_DB_PATH",
        str(PROJECT_ROOT / "data" / "processed" / "platform_logs.db"),
    )
).expanduser()

LOG_TABLE = "platform_request_logs"


def record_request_log(
    *,
    request_id: str,
    method: str,
    path: str,
    status_code: int,
    duration_ms: float,
) -> None:
    """Persist request metadata only; never store query parameters, bodies, or secrets."""
    PLATFORM_LOGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        with sqlite3.connect(PLATFORM_LOGS_PATH, timeout=2) as connection:
            connection.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {LOG_TABLE} (
                    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    occurred_at TEXT NOT NULL,
                    request_id TEXT NOT NULL,
                    method TEXT NOT NULL,
                    path TEXT NOT NULL,
                    status_code INTEGER NOT NULL,
                    duration_ms REAL NOT NULL
                )
                """
            )
            connection.execute(
                f"CREATE INDEX IF NOT EXISTS idx_{LOG_TABLE}_occurred_at ON {LOG_TABLE}(occurred_at DESC)"
            )
            connection.execute(
                f"""
                INSERT INTO {LOG_TABLE}
                    (occurred_at, request_id, method, path, status_code, duration_ms)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    request_id,
                    method[:12],
                    path[:300],
                    int(status_code),
                    max(float(duration_ms), 0),
                ),
            )
            connection.execute(
                f"DELETE FROM {LOG_TABLE} WHERE log_id <= (SELECT MAX(log_id) - 10000 FROM {LOG_TABLE})"
            )
    except sqlite3.Error:
        return


def list_request_logs(limit: int = 100, offset: int = 0, status_code: int | None = None) -> dict:
    if not 1 <= limit <= 500 or offset < 0:
        raise ValueError("limit 1-500 arasında ve offset negatif olmayan bir değer olmalıdır.")
    if not PLATFORM_LOGS_PATH.is_file():
        return {"total": 0, "limit": limit, "offset": offset, "items": []}
    with sqlite3.connect(PLATFORM_LOGS_PATH, timeout=2) as connection:
        connection.row_factory = sqlite3.Row
        exists = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (LOG_TABLE,),
        ).fetchone()
        if exists is None:
            return {"total": 0, "limit": limit, "offset": offset, "items": []}
        total = connection.execute(
            f"SELECT COUNT(*) FROM {LOG_TABLE} WHERE (? IS NULL OR status_code=?)",
            (status_code, status_code),
        ).fetchone()[0]
        rows = connection.execute(
            f"""
            SELECT occurred_at, request_id, method, path, status_code, duration_ms
            FROM {LOG_TABLE}
            WHERE (? IS NULL OR status_code=?)
            ORDER BY log_id DESC LIMIT ? OFFSET ?
            """,
            (status_code, status_code, limit, offset),
        ).fetchall()
    return {"total": total, "limit": limit, "offset": offset, "items": [dict(row) for row in rows]}
