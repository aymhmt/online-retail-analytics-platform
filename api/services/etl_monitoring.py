import json
import sqlite3
import uuid
from datetime import datetime, timezone

from api.services.warehouse import WAREHOUSE_PATH

ETL_RUNS_TABLE = "etl_job_runs"


def _connect_metadata(database_path=None) -> sqlite3.Connection:
    database_path = database_path or WAREHOUSE_PATH
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    connection.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {ETL_RUNS_TABLE} (
            run_id TEXT PRIMARY KEY,
            job_name TEXT NOT NULL,
            status TEXT NOT NULL,
            started_at TEXT NOT NULL,
            finished_at TEXT,
            duration_ms INTEGER,
            records_read INTEGER NOT NULL DEFAULT 0,
            records_processed INTEGER NOT NULL DEFAULT 0,
            records_rejected INTEGER NOT NULL DEFAULT 0,
            error_count INTEGER NOT NULL DEFAULT 0,
            error_message TEXT,
            details_json TEXT NOT NULL DEFAULT '{{}}'
        )
        """
    )
    connection.execute(
        f"CREATE INDEX IF NOT EXISTS idx_{ETL_RUNS_TABLE}_started_at "
        f"ON {ETL_RUNS_TABLE}(started_at DESC)"
    )
    return connection


def start_etl_run(job_name: str, database_path=None) -> tuple[str, str]:
    run_id = str(uuid.uuid4())
    started_at = datetime.now(timezone.utc).isoformat()
    with _connect_metadata(database_path) as connection:
        connection.execute(
            f"INSERT INTO {ETL_RUNS_TABLE} (run_id, job_name, status, started_at) "
            "VALUES (?, ?, 'running', ?)",
            (run_id, job_name, started_at),
        )
    return run_id, started_at


def finish_etl_run(
    run_id: str,
    *,
    status: str,
    duration_ms: int,
    records_read: int = 0,
    records_processed: int = 0,
    records_rejected: int = 0,
    error_count: int = 0,
    error_message: str | None = None,
    details: dict | None = None,
    database_path=None,
) -> None:
    if status not in {"succeeded", "failed"}:
        raise ValueError("ETL job durumu succeeded veya failed olmalıdır.")
    finished_at = datetime.now(timezone.utc).isoformat()
    with _connect_metadata(database_path) as connection:
        connection.execute(
            f"""
            UPDATE {ETL_RUNS_TABLE}
            SET status = ?, finished_at = ?, duration_ms = ?,
                records_read = ?, records_processed = ?, records_rejected = ?,
                error_count = ?, error_message = ?, details_json = ?
            WHERE run_id = ?
            """,
            (
                status,
                finished_at,
                max(int(duration_ms), 0),
                max(int(records_read), 0),
                max(int(records_processed), 0),
                max(int(records_rejected), 0),
                max(int(error_count), 0),
                error_message,
                json.dumps(details or {}, ensure_ascii=False),
                run_id,
            ),
        )


def list_etl_runs(limit: int = 50, database_path=None) -> list[dict]:
    if not 1 <= limit <= 100:
        raise ValueError("limit 1 ile 100 arasında olmalıdır.")
    database_path = database_path or WAREHOUSE_PATH
    if not database_path.is_file():
        return []
    with _connect_metadata(database_path) as connection:
        rows = connection.execute(
            f"SELECT * FROM {ETL_RUNS_TABLE} ORDER BY started_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    results = []
    for row in rows:
        item = dict(row)
        try:
            item["details"] = json.loads(item.pop("details_json"))
        except (TypeError, json.JSONDecodeError):
            item["details"] = {}
            item.pop("details_json", None)
        results.append(item)
    return results