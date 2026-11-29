import os
import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
WAREHOUSE_PATH = Path(
    os.getenv(
        "VEGA_WAREHOUSE_PATH",
        str(PROJECT_ROOT / "data" / "processed" / "veri_ambari.db"),
    )
).expanduser()

WAREHOUSE_TABLES = (
    "dim_musteri",
    "dim_hesap",
    "dim_departman",
    "fact_islem",
    "fact_gider",
)


def connect_warehouse(write: bool = False) -> sqlite3.Connection:
    if not WAREHOUSE_PATH.is_file():
        raise FileNotFoundError(f"Veri ambarı bulunamadı: {WAREHOUSE_PATH}")

    if write:
        connection = sqlite3.connect(WAREHOUSE_PATH, timeout=10)
    else:
        connection = sqlite3.connect(f"{WAREHOUSE_PATH.resolve().as_uri()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def fetch_all(sql: str, parameters: tuple = ()) -> list[dict]:
    with connect_warehouse() as connection:
        rows = connection.execute(sql, parameters).fetchall()
    return [dict(row) for row in rows]


def fetch_one(sql: str, parameters: tuple = ()) -> dict:
    with connect_warehouse() as connection:
        row = connection.execute(sql, parameters).fetchone()
    return dict(row) if row else {}


def get_table_counts() -> dict[str, int]:
    with connect_warehouse() as connection:
        return {
            table: connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            for table in WAREHOUSE_TABLES
        }