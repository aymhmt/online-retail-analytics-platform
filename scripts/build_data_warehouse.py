import os
import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
import pandas as pd
import sqlite3
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

if __package__:
    from .data_sources import normalize_source_columns, read_api_frame, read_tabular_file
    from .data_cleaning import clean_records
else:
    from data_sources import normalize_source_columns, read_api_frame, read_tabular_file
    from data_cleaning import clean_records

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

MYSQL_USER = os.getenv("VEGA_MYSQL_USER", os.getenv("MYSQL_USER", "root"))
MYSQL_PASSWORD = os.getenv("VEGA_MYSQL_PASSWORD", os.getenv("MYSQL_PASSWORD", ""))
MYSQL_HOST = os.getenv("VEGA_MYSQL_HOST", os.getenv("MYSQL_HOST", "127.0.0.1"))
MYSQL_PORT = int(os.getenv("VEGA_MYSQL_PORT", os.getenv("MYSQL_PORT", "3306")))
MYSQL_DB = os.getenv("VEGA_MYSQL_DATABASE", os.getenv("MYSQL_DATABASE", "finance_data"))
GIDER_CSV = Path(os.getenv(
    "VEGA_EXPENSE_CSV",
    str(PROJECT_ROOT / "data" / "processed" / "expense_report_clean.csv"),
))
OUTPUT_DB = Path(os.getenv(
    "VEGA_WAREHOUSE_PATH",
    str(PROJECT_ROOT / "data" / "processed" / "veri_ambari.db"),
))

API_TOKEN = os.getenv("VEGA_SOURCE_API_TOKEN")
API_ENDPOINTS = {
    "customers": os.getenv("VEGA_API_CUSTOMERS_URL"),
    "accounts": os.getenv("VEGA_API_ACCOUNTS_URL"),
    "transactions": os.getenv("VEGA_API_TRANSACTIONS_URL"),
    "expenses": os.getenv("VEGA_API_EXPENSES_URL"),
}

TABLE_KEYS = {
    "customers": "customer_id",
    "accounts": "account_id",
    "transactions": "transaction_id",
}


def mysql_baglanti():
    if not MYSQL_PASSWORD:
        return None
    url = URL.create(
        "mysql+mysqlconnector",
        username=MYSQL_USER,
        password=MYSQL_PASSWORD,
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        database=MYSQL_DB,
    )
    return create_engine(url)


def load_source_table(table: str, engine, primary_key: str) -> pd.DataFrame:
    frames = []
    if engine is not None:
        mysql_frame = pd.read_sql(f"SELECT * FROM {table}", engine)
        mysql_frame["_etl_source"] = "mysql"
        frames.append(mysql_frame)

    endpoint = API_ENDPOINTS[table]
    if endpoint:
        api_frame = normalize_source_columns(read_api_frame(endpoint, API_TOKEN), table)
        api_frame["_etl_source"] = "rest_api"
        frames.append(api_frame)

    if not frames:
        raise RuntimeError(
            f"{table} için MySQL bağlantısı veya VEGA_API_{table.upper()}_URL gerekli."
        )

    combined = pd.concat(frames, ignore_index=True, sort=False)
    if primary_key not in combined.columns:
        raise ValueError(f"{table} kaynağında '{primary_key}' alanı bulunamadı.")
    return combined


def load_expenses() -> pd.DataFrame:
    frames = []
    if GIDER_CSV.is_file():
        file_frame = read_tabular_file(GIDER_CSV)
        file_frame["_etl_source"] = "file"
        frames.append(file_frame)
    if API_ENDPOINTS["expenses"]:
        api_frame = normalize_source_columns(
            read_api_frame(API_ENDPOINTS["expenses"], API_TOKEN),
            "expenses",
        )
        api_frame["_etl_source"] = "rest_api"
        frames.append(api_frame)
    if not frames:
        raise RuntimeError(
            "Gider verisi için VEGA_EXPENSE_CSV dosyası veya VEGA_API_EXPENSES_URL gerekli."
        )

    expenses = pd.concat(frames, ignore_index=True, sort=False)
    expenses = normalize_source_columns(expenses, "expenses")
    required = {"tarih", "tutar"}
    missing = required.difference(expenses.columns)
    if missing:
        raise ValueError(f"Gider kaynağında zorunlu alanlar eksik: {sorted(missing)}")

    expenses["gider_id"] = range(1, len(expenses) + 1)
    return expenses


def build_departments(expenses: pd.DataFrame) -> pd.DataFrame:
    names = sorted(expenses["departman"].dropna().astype(str).unique())
    existing: dict[str, int] = {}
    if OUTPUT_DB.is_file():
        with sqlite3.connect(OUTPUT_DB) as connection:
            has_table = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='dim_departman'"
            ).fetchone()
            if has_table:
                existing = {
                    str(name): int(department_id)
                    for department_id, name in connection.execute(
                        "SELECT departman_id, departman_adi FROM dim_departman"
                    ).fetchall()
                    if name is not None
                }

    next_id = max(existing.values(), default=0) + 1
    rows = []
    for name in names:
        if name not in existing:
            existing[name] = next_id
            next_id += 1
        rows.append({"departman_id": existing[name], "departman_adi": name})
    return pd.DataFrame(rows, columns=["departman_id", "departman_adi"])


def _quote_identifier(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def _sqlite_compatible_frame(frame: pd.DataFrame) -> pd.DataFrame:
    normalized = frame.copy()
    for column in normalized.columns:
        normalized[column] = normalized[column].map(
            lambda value: value.isoformat(sep=" ")
            if isinstance(value, pd.Timestamp)
            else value
        )
    return normalized


def _stage_warehouse_tables(connection, tables, staging: dict) -> None:
    for table, (frame, key) in tables.items():
        if key not in frame.columns:
            raise ValueError(f"{table} kaynak verisinde anahtar alanı '{key}' bulunamadı.")
        stage = f"_stage_{table}_{uuid.uuid4().hex}"
        _sqlite_compatible_frame(frame).to_sql(stage, connection, if_exists="fail", index=False)
        staging[table] = (stage, key)


def _table_exists(connection, table: str) -> bool:
    return connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table,),
    ).fetchone() is not None


def _merge_staged_table(connection, table: str, stage: str, key: str, replace: bool) -> int:
    target_sql = _quote_identifier(table)
    stage_sql = _quote_identifier(stage)
    key_sql = _quote_identifier(key)
    if not _table_exists(connection, table):
        connection.execute(f"CREATE TABLE {target_sql} AS SELECT * FROM {stage_sql} WHERE 0")
    if replace:
        connection.execute(f"DELETE FROM {target_sql}")

    target_columns = {row[1] for row in connection.execute(f"PRAGMA table_info({target_sql})")}
    stage_info = connection.execute(f"PRAGMA table_info({stage_sql})").fetchall()
    stage_columns = {row[1] for row in stage_info}
    columns = [row[1] for row in stage_info if row[1] in target_columns]
    if key not in stage_columns or key not in target_columns:
        raise ValueError(f"{table} hedefinde upsert anahtarı '{key}' bulunamadı.")

    column_sql = ", ".join(_quote_identifier(column) for column in columns)
    connection.execute(
        f"DELETE FROM {target_sql} WHERE {key_sql} IN "
        f"(SELECT {key_sql} FROM {stage_sql} WHERE {key_sql} IS NOT NULL)"
    )
    connection.execute(
        f"INSERT INTO {target_sql} ({column_sql}) SELECT {column_sql} FROM {stage_sql}"
    )
    return connection.execute(f"SELECT COUNT(*) FROM {stage_sql}").fetchone()[0]


def _create_key_indexes(connection, staging: dict) -> None:
    for table, index_name, key in (
        ("dim_musteri", "ux_dim_musteri_musteri_id", "musteri_id"),
        ("dim_hesap", "ux_dim_hesap_hesap_id", "hesap_id"),
        ("fact_islem", "ux_fact_islem_islem_id", "islem_id"),
    ):
        if table in staging:
            connection.execute(
                f"CREATE UNIQUE INDEX IF NOT EXISTS {_quote_identifier(index_name)} "
                f"ON {_quote_identifier(table)} ({_quote_identifier(key)})"
            )


def _invalidate_assessment_snapshots(connection, staging: dict) -> None:
    if "fact_islem" in staging and _table_exists(connection, "transaction_anomaly_assessments"):
        connection.execute("DELETE FROM transaction_anomaly_assessments")

    refreshes_customer_cohort = {"dim_musteri", "dim_hesap", "fact_islem"}.intersection(staging)
    if refreshes_customer_cohort:
        for table in ("churn_customer_assessments", "churn_assessment_metadata"):
            if _table_exists(connection, table):
                connection.execute(f"DELETE FROM {_quote_identifier(table)}")


def _drop_staging_tables(connection, staging: dict, *, if_exists: bool) -> None:
    clause = "IF EXISTS " if if_exists else ""
    for stage, _ in staging.values():
        connection.execute(f"DROP TABLE {clause}{_quote_identifier(stage)}")


def write_warehouse_tables(
    tables: dict[str, tuple[pd.DataFrame, str]],
    *,
    replace_tables: set[str] | None = None,
) -> int:
    """Safely upsert staged rows without dropping existing warehouse tables or stale rows."""
    replace_tables = replace_tables or set()
    OUTPUT_DB.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(OUTPUT_DB)
    staging: dict[str, tuple[str, str]] = {}
    try:
        _stage_warehouse_tables(connection, tables, staging)

        connection.commit()
        connection.execute("BEGIN IMMEDIATE")
        written = 0
        for table, (stage, key) in staging.items():
            written += _merge_staged_table(
                connection,
                table,
                stage,
                key,
                replace=table in replace_tables,
            )

        _create_key_indexes(connection, staging)
        _invalidate_assessment_snapshots(connection, staging)
        _drop_staging_tables(connection, staging, if_exists=False)
        connection.commit()
        return written
    except Exception:
        connection.rollback()
        _drop_staging_tables(connection, staging, if_exists=True)
        connection.commit()
        raise
    finally:
        connection.close()


def backup_warehouse(database_path: Path | None = None) -> Path | None:
    database_path = database_path or OUTPUT_DB
    if not database_path.is_file():
        return None
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = database_path.with_name(
        f"{database_path.stem}.preclean-{timestamp}{database_path.suffix}"
    )
    with sqlite3.connect(database_path) as source, sqlite3.connect(backup_path) as backup:
        source.backup(backup)
    return backup_path


def deduplicate_existing_warehouse(database_path: Path | None = None) -> dict[str, int]:
    """Keep the last-loaded source row for each existing dimension and transaction key."""
    database_path = database_path or OUTPUT_DB
    if not database_path.is_file():
        raise FileNotFoundError(f"Veri ambarı bulunamadı: {database_path}")
    backup_path = backup_warehouse(database_path)
    if backup_path is None:
        raise FileNotFoundError(f"Veri ambarı yedeği oluşturulamadı: {database_path}")

    keys = {
        "dim_musteri": ("musteri_id", "ux_dim_musteri_musteri_id"),
        "dim_hesap": ("hesap_id", "ux_dim_hesap_hesap_id"),
        "fact_islem": ("islem_id", "ux_fact_islem_islem_id"),
    }
    removed: dict[str, int] = {}
    with sqlite3.connect(database_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        for table, (key, index_name) in keys.items():
            if not _table_exists(connection, table):
                raise ValueError(f"Tekilleştirme için gerekli tablo bulunamadı: {table}")
            before = connection.execute(
                f"SELECT COUNT(*) FROM {_quote_identifier(table)}"
            ).fetchone()[0]
            connection.execute(
                f"""
                DELETE FROM {_quote_identifier(table)}
                WHERE rowid NOT IN (
                    SELECT MAX(rowid)
                    FROM {_quote_identifier(table)}
                    GROUP BY {_quote_identifier(key)}
                )
                """
            )
            after = connection.execute(
                f"SELECT COUNT(*) FROM {_quote_identifier(table)}"
            ).fetchone()[0]
            removed[table] = before - after
            connection.execute(
                f"CREATE UNIQUE INDEX IF NOT EXISTS {_quote_identifier(index_name)} "
                f"ON {_quote_identifier(table)} ({_quote_identifier(key)})"
            )

        for table in ("transaction_anomaly_assessments", "churn_customer_assessments", "churn_assessment_metadata"):
            if _table_exists(connection, table):
                connection.execute(f"DELETE FROM {_quote_identifier(table)}")
    return removed


def write_cleaning_rejections(run_id: str, rejected: list[dict], database_path: Path = OUTPUT_DB) -> None:
    if not rejected:
        return
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS etl_cleaning_rejections (
                rejection_id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                entity TEXT NOT NULL,
                source TEXT NOT NULL,
                record_key_hash TEXT,
                reason_codes TEXT NOT NULL,
                payload_sha256 TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.executemany(
            """
            INSERT INTO etl_cleaning_rejections
                (run_id, entity, source, record_key_hash, reason_codes, payload_sha256)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    run_id,
                    item["entity"],
                    item["source"],
                    item["record_key_hash"],
                    item["reason_codes"],
                    item["payload_sha256"],
                )
                for item in rejected
            ],
        )


def _run_etl(rebuild_clean: bool = False) -> dict:
    engine = mysql_baglanti()
    if engine is not None:
        print("MySQL bağlantısı etkin.")
    else:
        print("MySQL atlandı; yapılandırılmış REST API kaynakları kullanılacak.")

    raw_customers = load_source_table("customers", engine, TABLE_KEYS["customers"])
    raw_accounts = load_source_table("accounts", engine, TABLE_KEYS["accounts"])
    raw_transactions = load_source_table("transactions", engine, TABLE_KEYS["transactions"])

    print("CSV / Excel / REST gider kaynağı okunuyor...")
    raw_expenses = load_expenses()
    if engine is not None:
        engine.dispose()

    customer_result = clean_records("customers", raw_customers, primary_key="customer_id")
    customer_ids = set(customer_result.frame["customer_id"].dropna())
    account_result = clean_records(
        "accounts",
        raw_accounts,
        primary_key="account_id",
        references={"customer_id": customer_ids},
    )
    account_ids = set(account_result.frame["account_id"].dropna())
    transaction_result = clean_records(
        "transactions",
        raw_transactions,
        primary_key="transaction_id",
        references={"account_id": account_ids},
    )
    expense_result = clean_records("expenses", raw_expenses, primary_key="gider_id")

    customers = customer_result.frame
    accounts = account_result.frame
    transactions = transaction_result.frame
    gider = expense_result.frame
    cleaning_results = {
        "customers": customer_result,
        "accounts": account_result,
        "transactions": transaction_result,
        "expenses": expense_result,
    }
    cleaning_rejections = [
        rejection
        for result in cleaning_results.values()
        for rejection in result.rejected
    ]
    cleaning_stats = {entity: result.stats for entity, result in cleaning_results.items()}
    print(
        "Temizlik sonrası satırlar: "
        f"customers={len(customers)}/{len(raw_customers)}, "
        f"accounts={len(accounts)}/{len(raw_accounts)}, "
        f"transactions={len(transactions)}/{len(raw_transactions)}, "
        f"expenses={len(gider)}/{len(raw_expenses)}"
    )

    dim_musteri = customers.rename(columns={
        "customer_id": "musteri_id", "full_name": "ad_soyad",
        "email": "eposta", "phone": "telefon", "city": "sehir",
        "segment": "segment", "registration_date": "kayit_tarihi",
    })

    dim_hesap = accounts.rename(columns={
        "account_id": "hesap_id", "customer_id": "musteri_id",
        "account_type": "hesap_turu", "balance": "bakiye",
        "opened_date": "acilis_tarihi", "status": "durum",
    })

    dim_departman = build_departments(gider)

    fact_islem = transactions.rename(columns={
        "transaction_id": "islem_id", "account_id": "hesap_id",
        "tx_date": "islem_tarihi", "amount": "tutar",
        "tx_type": "islem_turu", "channel": "kanal", "description": "aciklama",
    })

    fact_gider = gider.merge(
        dim_departman,
        left_on="departman",
        right_on="departman_adi",
        how="left",
        validate="many_to_one",
    )
    fact_gider = fact_gider[["gider_id", "departman_id", "tarih", "kategori", 
                             "tutar", "aciklama", "onaylayan", "tutar_gecerli_mi",
                               "tarih_gecerli_mi"]]

    table_frames = {
        "dim_musteri": (dim_musteri, "musteri_id"),
        "dim_hesap": (dim_hesap, "hesap_id"),
        "dim_departman": (dim_departman, "departman_id"),
        "fact_islem": (fact_islem, "islem_id"),
        "fact_gider": (fact_gider, "gider_id"),
    }

    replace_tables = (
        set(table_frames)
        if rebuild_clean
        else {"dim_musteri", "dim_hesap", "fact_islem"}
    )
    backup_path = backup_warehouse() if rebuild_clean else None
    if backup_path:
        print(f"Veri ambarı yedeği oluşturuldu: {backup_path}")
        
    records_processed = write_warehouse_tables(
        table_frames,
        replace_tables=replace_tables
    )

    print(f"\nVeri ambarı oluşturuldu: {OUTPUT_DB}")
    print("Tablolar: dim_musteri, dim_hesap, dim_departman, fact_islem, fact_gider")

    conn = sqlite3.connect(OUTPUT_DB)
    ornek = pd.read_sql("""
        SELECT d.departman_adi, COUNT(*) AS gider_sayisi, ROUND(SUM(f.tutar), 2) AS toplam_tutar
        FROM fact_gider f
        JOIN dim_departman d ON f.departman_id = d.departman_id
        WHERE f.tutar_gecerli_mi = 1
        GROUP BY d.departman_adi
        ORDER BY toplam_tutar DESC
    """, conn)
    conn.close()
    print("\nÖrnek sorgu - departman bazlı toplam gider:")
    print(ornek)
    records_read = len(raw_customers) + len(raw_accounts) + len(raw_transactions) + len(raw_expenses)
    records_rejected = sum(result.stats["rejected_rows"] for result in cleaning_results.values())
    return {
        "records_read": records_read,
        "records_processed": records_processed,
        "records_rejected": records_rejected,
        "cleaning_rejections": cleaning_rejections,
        "details": {
            "source_rows": {
                "customers": len(raw_customers),
                "accounts": len(raw_accounts),
                "transactions": len(raw_transactions),
                "expenses": len(raw_expenses),
            },
            "cleaning": cleaning_stats,
            "write_strategy": "staging_upsert_preserve_unmatched_rows",
        },
    }


def main():
    import argparse

    from api.services.etl_monitoring import finish_etl_run, start_etl_run

    parser = argparse.ArgumentParser(description="Kaynaklardan temizlenmiş veri ambarı üretir.")
    maintenance = parser.add_mutually_exclusive_group()
    maintenance.add_argument(
        "--rebuild-clean",
        action="store_true",
        help="SQLite yedeği alıp analitik tabloları temiz kaynak snapshot’ından baştan kurar.",
    )
    maintenance.add_argument(
        "--deduplicate-existing",
        action="store_true",
        help="Yedek alıp mevcut tablolarda aynı ID için son yüklenen kaydı korur.",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=os.getenv("VEGA_ETL_LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    logger = logging.getLogger("finance.etl")
    run_id, started_at = start_etl_run("warehouse_refresh", database_path=OUTPUT_DB)
    started = time.perf_counter()
    logger.info("ETL job started run_id=%s", run_id)
    try:
        if args.deduplicate_existing:
            removed = deduplicate_existing_warehouse()
            result = {
                "records_read": sum(removed.values()),
                "records_processed": 0,
                "records_rejected": sum(removed.values()),
                "details": {"deduplicated_records": removed},
            }
        else:
            result = _run_etl(rebuild_clean=args.rebuild_clean)
            write_cleaning_rejections(run_id, result["cleaning_rejections"], database_path=OUTPUT_DB)
    except Exception as error:
        duration_ms = int((time.perf_counter() - started) * 1000)
        finish_etl_run(
            run_id,
            status="failed",
            duration_ms=duration_ms,
            error_count=1,
            error_message=f"{type(error).__name__}: ETL job failed; details are in the local process log.",
            details={"started_at": started_at},
            database_path=OUTPUT_DB,
        )
        logger.exception("ETL job failed run_id=%s error_type=%s", run_id, type(error).__name__)
        raise

    duration_ms = int((time.perf_counter() - started) * 1000)
    finish_etl_run(
        run_id,
        status="succeeded",
        duration_ms=duration_ms,
        records_read=result["records_read"],
        records_processed=result["records_processed"],
        records_rejected=result["records_rejected"],
        details=result["details"],
        database_path=OUTPUT_DB,
    )
    logger.info(
        "ETL job succeeded run_id=%s duration_ms=%s records_read=%s records_processed=%s records_rejected=%s",
        run_id,
        duration_ms,
        result["records_read"],
        result["records_processed"],
        result["records_rejected"],
    )

if __name__ == "__main__":
    main()