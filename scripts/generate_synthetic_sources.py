"""Replace demo source data with one coherent synthetic dataset."""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import random
import shutil
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import text

from scripts.build_data_warehouse import mysql_baglanti

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

MYSQL_TABLE_COLUMNS = {
    "customers": (
        "customer_id", "full_name", "email", "phone", "city", "segment",
        "registration_date",
    ),
    "accounts": (
        "account_id", "customer_id", "account_type", "balance", "opened_date",
        "status",
    ),
    "transactions": (
        "transaction_id", "account_id", "tx_date", "amount", "tx_type",
        "channel", "description",
    ),
}

FIRST_NAMES = (
    "Ada", "Ahmet", "Aylin", "Baran", "Bora", "Cem", "Deniz", "Derya",
    "Ece", "Efe", "Elif", "Emre", "Esra", "Hakan", "Ipek", "Kaan", "Mert",
    "Mina", "Ozan", "Selin", "Seda", "Umut", "Yasemin",
)
LAST_NAMES = (
    "Acar", "Aksoy", "Arslan", "Aydin", "Celik", "Demir", "Erdem", "Gunes",
    "Kaya", "Kilic", "Kurt", "Polat", "Sahin", "Tas", "Yildiz", "Yilmaz",
)
CITIES = (
    "Adana", "Ankara", "Antalya", "Bursa", "Eskisehir", "Gaziantep",
    "Istanbul", "Izmir", "Kayseri", "Konya", "Mersin", "Samsun",
)
SEGMENTS = ("Bireysel", "KOBI", "Kurumsal", "Premium")
ACCOUNT_TYPES = (
    "Vadesiz Mevduat", "Vadeli Mevduat", "Yatirim Hesabi",
    "Emeklilik Hesabi",
)
TRANSACTION_TYPES = (
    "EFT", "Havale", "Para Yatirma", "Para Cekme", "Kartli Odeme",
    "Fatura Odeme", "Yatirim Alimi",
)
CHANNELS = ("Mobil Uygulama", "Internet Subesi", "ATM", "Sube", "Cagri Merkezi")
DEPARTMENTS = ("Muhasebe", "Pazarlama", "Insan Kaynaklari", "Satis", "Operasyon", "IT")
EXPENSE_CATEGORIES = (
    "Seyahat", "Yazilim Lisansi", "Ofis Gideri", "Egitim",
    "Kirtasiye", "Yol/Yemek",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--customers", type=int, default=2000)
    parser.add_argument("--accounts", type=int, default=2500)
    parser.add_argument("--transactions", type=int, default=10000)
    parser.add_argument("--expenses", type=int, default=329)
    parser.add_argument("--seed", type=int, default=20261007)
    parser.add_argument(
        "--replace-existing",
        action="store_true",
        required=True,
        help="Back up and replace current demo records in MySQL, API fixture, and CSV.",
    )
    return parser.parse_args()


def _random_date(rng: random.Random, start: date, end: date) -> str:
    return (start + timedelta(days=rng.randrange((end - start).days + 1))).isoformat()


def _build_customers(
    count: int,
    split_at: int,
    rng: random.Random,
    today: date,
) -> tuple[list[dict], list[dict], dict[int, str]]:
    mysql_customers = []
    api_customers = []
    customer_sources = {}
    for customer_id in range(1, count + 1):
        customer = {
            "customer_id": customer_id,
            "full_name": f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
            "email": f"musteri{customer_id:06d}@example.com",
            "phone": f"+905{rng.randrange(100000000, 1000000000)}",
            "city": rng.choice(CITIES),
            "segment": rng.choice(SEGMENTS),
            "registration_date": _random_date(
                rng, date(2016, 1, 1), today - timedelta(days=30)
            ),
        }
        source = "mysql" if customer_id <= split_at else "api"
        customer_sources[customer_id] = source
        (mysql_customers if source == "mysql" else api_customers).append(customer)
    return mysql_customers, api_customers, customer_sources


def _build_accounts(
    count: int,
    customer_count: int,
    customer_sources: dict[int, str],
    rng: random.Random,
    today: date,
) -> tuple[list[dict], list[dict], dict[int, int]]:
    mysql_accounts = []
    api_accounts = []
    account_customers = {}
    for account_id in range(1, count + 1):
        customer_id = 1 + ((account_id - 1) % customer_count)
        source = customer_sources[customer_id]
        account = {
            "account_id": account_id,
            "customer_id": customer_id,
            "account_type": rng.choice(ACCOUNT_TYPES),
            "balance": round(rng.uniform(100, 750000), 2),
            "opened_date": _random_date(
                rng, date(2018, 1, 1), today - timedelta(days=1)
            ),
            "status": rng.choices(
                ("Aktif", "Pasif", "Donduruldu"), weights=(88, 8, 4), k=1
            )[0],
        }
        account_customers[account_id] = customer_id
        (mysql_accounts if source == "mysql" else api_accounts).append(account)
    return mysql_accounts, api_accounts, account_customers


def _build_transactions(
    count: int,
    account_count: int,
    account_customers: dict[int, int],
    customer_sources: dict[int, str],
    rng: random.Random,
    today: date,
) -> tuple[list[dict], list[dict]]:
    mysql_transactions = []
    api_transactions = []
    for transaction_id in range(1, count + 1):
        account_id = 1 + ((transaction_id - 1) % account_count)
        customer_id = account_customers[account_id]
        source = customer_sources[customer_id]
        transaction_type = rng.choice(TRANSACTION_TYPES)
        amount = round(rng.lognormvariate(7.5, 1.0), 2)
        if transaction_type in {"Para Cekme", "Yatirim Alimi"}:
            amount = -amount
        transaction = {
            "transaction_id": transaction_id,
            "account_id": account_id,
            "tx_date": f"{_random_date(rng, date(2022, 1, 1), today)} "
            f"{rng.randrange(24):02d}:{rng.randrange(60):02d}:00",
            "amount": amount,
            "tx_type": transaction_type,
            "channel": rng.choice(CHANNELS),
            "description": f"{transaction_type} islemi",
        }
        (mysql_transactions if source == "mysql" else api_transactions).append(transaction)
    return mysql_transactions, api_transactions


def _build_expenses(count: int, rng: random.Random, today: date) -> list[dict]:
    expenses = []
    for _ in range(count):
        category = rng.choice(EXPENSE_CATEGORIES)
        expenses.append(
            {
                "tarih": _random_date(rng, date(2023, 1, 1), today),
                "departman": rng.choice(DEPARTMENTS),
                "kategori": category,
                "tutar": round(rng.uniform(250, 95000), 2),
                "aciklama": f"{category} gider kaydi",
                "onaylayan": f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
                "tutar_gecerli_mi": True,
                "tarih_gecerli_mi": True,
            }
        )
    return expenses


def build_datasets(
    *,
    customer_count: int,
    account_count: int,
    transaction_count: int,
    expense_count: int,
    seed: int,
    today: date | None = None,
) -> tuple[dict[str, list[dict]], dict[str, list[dict]], list[dict]]:
    if min(customer_count, account_count, transaction_count, expense_count) < 1:
        raise ValueError("Tüm kayıt sayıları en az 1 olmalıdır.")

    rng = random.Random(seed)
    today = today or date.today()
    split_at = (customer_count + 1) // 2
    mysql_customers, api_customers, customer_sources = _build_customers(
        customer_count, split_at, rng, today
    )
    mysql_accounts, api_accounts, account_customers = _build_accounts(
        account_count, customer_count, customer_sources, rng, today
    )
    mysql_transactions, api_transactions = _build_transactions(
        transaction_count,
        account_count,
        account_customers,
        customer_sources,
        rng,
        today,
    )
    api_source = {
        "customers": api_customers,
        "accounts": api_accounts,
        "transactions": api_transactions,
        "expenses": [],
    }
    mysql_source = {
        "customers": mysql_customers,
        "accounts": mysql_accounts,
        "transactions": mysql_transactions,
    }

    return mysql_source, api_source, _build_expenses(expense_count, rng, today)


def _records_for_backup(connection, table: str) -> list[dict]:
    rows = connection.execute(text(f"SELECT * FROM `{table}`")).mappings().all()
    return [dict(row) for row in rows]


def _backup_sources(
    engine,
    csv_path: Path,
    api_path: Path,
    obsolete_workbook: Path,
    backup_dir: Path,
) -> Path:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_path = backup_dir / f"synthetic_source_backup_{timestamp}.json.gz"

    with engine.connect() as connection, gzip.open(backup_path, "wt", encoding="utf-8") as output:
        existing = {
            table: _records_for_backup(connection, table)
            for table in MYSQL_TABLE_COLUMNS
        }
        json.dump(existing, output, ensure_ascii=False, default=str)

    mysql_dump_path = PROJECT_ROOT / "data" / "raw" / "vega_finance_mysql_dump.sql"
    for source_path in (csv_path, api_path, mysql_dump_path, obsolete_workbook):
        if source_path.is_file():
            backup_copy = backup_dir / f"{timestamp}_{source_path.name}"
            shutil.copy2(source_path, backup_copy)
    return backup_path


def _sql_literal(value: object) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return repr(value)
    return "'" + str(value).replace("'", "''") + "'"


def _write_mysql_dump_atomically(
    path: Path,
    source: dict[str, list[dict]],
) -> None:
    statements = [
        "-- Synthetic demo source data; generated by scripts.generate_synthetic_sources.",
        "SET FOREIGN_KEY_CHECKS = 0;",
        "DROP TABLE IF EXISTS `transactions`;",
        "DROP TABLE IF EXISTS `accounts`;",
        "DROP TABLE IF EXISTS `customers`;",
        """
        CREATE TABLE `customers` (
            `customer_id` INT PRIMARY KEY,
            `full_name` VARCHAR(100),
            `email` VARCHAR(100),
            `phone` VARCHAR(50),
            `city` VARCHAR(50),
            `segment` VARCHAR(30),
            `registration_date` DATE
        );
        """,
        """
        CREATE TABLE `accounts` (
            `account_id` INT PRIMARY KEY,
            `customer_id` INT,
            `account_type` VARCHAR(30),
            `balance` DECIMAL(14,2),
            `opened_date` DATE,
            `status` VARCHAR(20),
            FOREIGN KEY (`customer_id`) REFERENCES `customers` (`customer_id`)
        );
        """,
        """
        CREATE TABLE `transactions` (
            `transaction_id` INT PRIMARY KEY,
            `account_id` INT,
            `tx_date` DATETIME,
            `amount` DECIMAL(14,2),
            `tx_type` VARCHAR(30),
            `channel` VARCHAR(30),
            `description` VARCHAR(200),
            FOREIGN KEY (`account_id`) REFERENCES `accounts` (`account_id`)
        );
        """,
    ]
    for table, columns in MYSQL_TABLE_COLUMNS.items():
        for row in source[table]:
            values = ", ".join(_sql_literal(row[column]) for column in columns)
            statements.append(f"INSERT INTO `{table}` VALUES ({values});")
    statements.extend(("SET FOREIGN_KEY_CHECKS = 1;", ""))

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text("\n".join(statements), encoding="utf-8")
    temporary.replace(path)


def _write_mysql_source(engine, source: dict[str, list[dict]]) -> None:
    from sqlalchemy import inspect

    inspector = inspect(engine)
    for table, columns in MYSQL_TABLE_COLUMNS.items():
        if not inspector.has_table(table):
            raise RuntimeError(f"MySQL kaynak tablosu bulunamadı: {table}")
        available_columns = {column["name"] for column in inspector.get_columns(table)}
        missing = set(columns).difference(available_columns)
        if missing:
            raise RuntimeError(
                f"MySQL {table} tablosunda zorunlu kolon eksik: {sorted(missing)}"
            )

    with engine.begin() as connection:
        connection.execute(text("DELETE FROM `transactions`"))
        connection.execute(text("DELETE FROM `accounts`"))
        connection.execute(text("DELETE FROM `customers`"))

        for table, columns in MYSQL_TABLE_COLUMNS.items():
            rows = source[table]
            if not rows:
                continue
            column_sql = ", ".join(f"`{column}`" for column in columns)
            parameter_sql = ", ".join(f":{column}" for column in columns)
            connection.execute(
                text(f"INSERT INTO `{table}` ({column_sql}) VALUES ({parameter_sql})"),
                [{column: row[column] for column in columns} for row in rows],
            )


def _write_json_atomically(path: Path, content: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(content, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary.replace(path)


def _write_csv_atomically(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    columns = (
        "tarih", "departman", "kategori", "tutar", "aciklama", "onaylayan",
        "tutar_gecerli_mi", "tarih_gecerli_mi",
    )
    with temporary.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def replace_sources(
    mysql_source: dict[str, list[dict]],
    api_source: dict[str, list[dict]],
    expenses: list[dict],
) -> Path:
    engine = mysql_baglanti()
    if engine is None:
        raise RuntimeError(
            "Sentetik kaynakları yenilemek için .env içinde MySQL parolası yapılandırılmalı."
        )

    csv_path = Path(
        os.getenv(
            "VEGA_EXPENSE_CSV",
            str(PROJECT_ROOT / "data" / "processed" / "expense_report_clean.csv"),
        )
    ).expanduser()
    if not csv_path.is_absolute():
        csv_path = PROJECT_ROOT / csv_path
    api_path = Path(
        os.getenv(
            "VEGA_SYNTHETIC_API_DATA",
            str(PROJECT_ROOT / "data" / "source_api" / "synthetic_sources.json"),
        )
    ).expanduser()
    if not api_path.is_absolute():
        api_path = PROJECT_ROOT / api_path
    backup_dir = PROJECT_ROOT / "data" / "processed" / "source_backups"
    obsolete_workbook = (
        PROJECT_ROOT / "data" / "raw" / "Finance_Expense_Report_2026_H1.xlsx"
    )

    try:
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        api_path.parent.mkdir(parents=True, exist_ok=True)
        backup_path = _backup_sources(
            engine,
            csv_path,
            api_path,
            obsolete_workbook,
            backup_dir,
        )
        _write_csv_atomically(csv_path, expenses)
        _write_json_atomically(api_path, api_source)
        _write_mysql_source(engine, mysql_source)
        _write_mysql_dump_atomically(
            PROJECT_ROOT / "data" / "raw" / "vega_finance_mysql_dump.sql",
            mysql_source,
        )
        if obsolete_workbook.is_file():
            obsolete_workbook.unlink()
        return backup_path
    finally:
        engine.dispose()


def main() -> int:
    args = parse_args()
    mysql_source, api_source, expenses = build_datasets(
        customer_count=args.customers,
        account_count=args.accounts,
        transaction_count=args.transactions,
        expense_count=args.expenses,
        seed=args.seed,
    )
    backup_path = replace_sources(mysql_source, api_source, expenses)
    print("MySQL + API + CSV kaynakları sentetik veriyle yenilendi.")
    print(f"Kaynak yedeği: {backup_path}")
    print(
        "Kayıtlar: "
        f"MySQL müşteri/hesap/işlem="
        f"{len(mysql_source['customers'])}/{len(mysql_source['accounts'])}/"
        f"{len(mysql_source['transactions'])}, "
        f"API müşteri/hesap/işlem="
        f"{len(api_source['customers'])}/{len(api_source['accounts'])}/"
        f"{len(api_source['transactions'])}, "
        f"CSV gider={len(expenses)}"
    )
    print(
        "Sonraki adım: API servisi .env'deki kaynak portunda çalışırken "
        "`python -m scripts.build_data_warehouse --rebuild-clean` komutunu çalıştırın."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
