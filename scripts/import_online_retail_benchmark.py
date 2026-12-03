from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import math
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import zipfile

from io import BytesIO

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
DATASET_MEMBER = "Online Retail.xlsx"
DATASET_DOI = "10.24432/C5BW33"
DATASET_LICENSE = "Creative Commons Attribution 4.0 International (CC BY 4.0)"
DATASET_ATTRIBUTION = (
    "Chen, D. (2015). Online Retail [Dataset]. "
    "UCI Machine Learning Repository. https://doi.org/10.24432/C5BW33."
)
DEFAULT_ARCHIVE = Path(
    os.getenv(
        "RETAIL_ARCHIVE",
        str(PROJECT_ROOT / "data" / "public_datasets" / "online_retail.zip"),
    )
).expanduser()
DEFAULT_DATABASE = Path(
    os.getenv(
        "RETAIL_WAREHOUSE_PATH",
        str(PROJECT_ROOT / "data" / "processed" / "online_retail_benchmark.db"),
    )
).expanduser()

SOURCE_COLUMNS = {
    "InvoiceNo": "invoice_no",
    "StockCode": "stock_code",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoice_date",
    "UnitPrice": "unit_price_gbp",
    "CustomerID": "customer_id",
    "Country": "country",
}


def _identifier(value) -> str | None:
    if pd.isna(value):
        return None
    if isinstance(value, (int, float)) and math.isfinite(float(value)):
        if float(value).is_integer():
            return str(int(value))
    result = str(value).strip()
    return result or None


def prepare_dataset(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    missing = set(SOURCE_COLUMNS).difference(frame.columns)
    if missing:
        raise ValueError(f"UCI Online Retail dosyasında beklenen sütunlar eksik: {sorted(missing)}")

    transactions = frame.rename(columns=SOURCE_COLUMNS)[list(SOURCE_COLUMNS.values())].copy()
    transactions["invoice_no"] = transactions["invoice_no"].map(_identifier)
    transactions["stock_code"] = transactions["stock_code"].map(_identifier)
    transactions["customer_id"] = transactions["customer_id"].map(_identifier)
    transactions["country"] = transactions["country"].astype("string").str.strip()
    transactions["description"] = transactions["description"].astype("string").str.strip()
    transactions["quantity"] = pd.to_numeric(transactions["quantity"], errors="raise")
    transactions["unit_price_gbp"] = pd.to_numeric(
        transactions["unit_price_gbp"], errors="raise"
    )
    for column in ("quantity", "unit_price_gbp"):
        if not transactions[column].map(
            lambda value: math.isfinite(float(value))
        ).all():
            raise ValueError(f"{column} alanında sonlu olmayan sayısal değer var.")
    dates = pd.to_datetime(transactions["invoice_date"], errors="coerce")
    if dates.isna().any():
        raise ValueError("UCI Online Retail verisinde geçersiz InvoiceDate değeri var.")
    if transactions[["invoice_no", "stock_code"]].isna().any().any():
        raise ValueError("UCI Online Retail verisinde boş fatura veya ürün kimliği var.")

    transactions["invoice_date"] = dates.dt.strftime("%Y-%m-%d %H:%M:%S")
    transactions["line_total_gbp"] = (
        transactions["quantity"] * transactions["unit_price_gbp"]
    )
    if not transactions["line_total_gbp"].map(
        lambda value: math.isfinite(float(value))
    ).all():
        raise ValueError("line_total_gbp hesaplamasında sonlu olmayan değer oluştu.")
    transactions["is_cancellation"] = (
        transactions["invoice_no"].str.upper().str.startswith("C").astype("int8")
    )
    transactions.insert(0, "line_id", range(1, len(transactions) + 1))

    customers = (
        transactions.loc[transactions["customer_id"].notna(), ["customer_id", "country"]]
        .drop_duplicates(subset=["customer_id"], keep="first")
        .reset_index(drop=True)
    )
    return transactions, customers


def download_archive(destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_file = tempfile.NamedTemporaryFile(
        prefix=f"{destination.name}.",
        suffix=".part",
        dir=destination.parent,
        delete=False,
    )
    temporary_path = Path(temporary_file.name)
    temporary_file.close()
    request = Request(DATASET_URL, headers={"User-Agent": "RetailLensDatasetImporter/1.0"})
    try:
        with urlopen(request, timeout=60) as response, temporary_path.open("wb") as output:
            shutil.copyfileobj(response, output)
    except HTTPError as error:
        temporary_path.unlink(missing_ok=True)
        raise RuntimeError(f"UCI veri kümesi indirmesi HTTP {error.code} döndürdü.") from None
    except (URLError, TimeoutError) as error:
        temporary_path.unlink(missing_ok=True)
        raise RuntimeError(f"UCI veri kümesi indirilemedi: {type(error).__name__}.") from None
    except OSError:
        temporary_path.unlink(missing_ok=True)
        raise

    try:
        with zipfile.ZipFile(temporary_path) as archive:
            if DATASET_MEMBER not in archive.namelist() or archive.testzip() is not None:
                raise ValueError("UCI indirmesi beklenen, sağlam XLSX arşivi değil.")
    except (zipfile.BadZipFile, OSError, ValueError):
        temporary_path.unlink(missing_ok=True)
        raise

    temporary_path.replace(destination)
    return destination


def _read_archive(archive_path: Path) -> pd.DataFrame:
    try:
        with zipfile.ZipFile(archive_path) as archive:
            if DATASET_MEMBER not in archive.namelist():
                raise ValueError(f"Arşivde beklenen dosya bulunamadı: {DATASET_MEMBER}")
            content = BytesIO(archive.read(DATASET_MEMBER))
    except zipfile.BadZipFile as error:
        raise ValueError(f"Geçerli bir ZIP arşivi değil: {archive_path}") from error
    return pd.read_excel(content, engine="openpyxl")


def _write_database(
    transactions: pd.DataFrame,
    customers: pd.DataFrame,
    archive_path: Path,
    database_path: Path,
) -> None:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    archive_sha256 = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    products = (
        transactions.loc[:, ["stock_code", "description"]]
        .drop_duplicates(subset=["stock_code"], keep="first")
        .rename(columns={"stock_code": "product_id"})
        .reset_index(drop=True)
    )
    invoices = (
        transactions.loc[
            :, ["invoice_no", "customer_id", "invoice_date", "country", "is_cancellation"]
        ]
        .drop_duplicates(subset=["invoice_no"], keep="first")
        .reset_index(drop=True)
    )
    sales_lines = transactions[
        ["line_id", "invoice_no", "stock_code", "quantity", "unit_price_gbp", "line_total_gbp"]
    ].rename(columns={"stock_code": "product_id"})
    metadata = pd.DataFrame(
        [
            {
                "dataset_name": "UCI Online Retail",
                "source_url": "https://archive.ics.uci.edu/dataset/352/online+retail",
                "doi": DATASET_DOI,
                "license": DATASET_LICENSE,
                "attribution": DATASET_ATTRIBUTION,
                "imported_at_utc": datetime.now(timezone.utc).isoformat(),
                "archive_sha256": archive_sha256,
                "transaction_line_count": len(transactions),
                "customer_count": len(customers),
                "product_count": len(products),
                "invoice_count": len(invoices),
                "rows_without_customer_id": int(transactions["customer_id"].isna().sum()),
                "first_transaction_date": transactions["invoice_date"].min(),
                "last_transaction_date": transactions["invoice_date"].max(),
            }
        ]
    )

    temporary_file = tempfile.NamedTemporaryFile(
        prefix=".online-retail-benchmark-",
        suffix=".db",
        dir=database_path.parent,
        delete=False,
    )
    temporary_path = Path(temporary_file.name)
    temporary_file.close()
    try:
        with sqlite3.connect(temporary_path) as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.executescript(
                """
                CREATE TABLE dim_customer (
                    customer_id TEXT PRIMARY KEY,
                    country TEXT
                );
                CREATE TABLE dim_product (
                    product_id TEXT PRIMARY KEY,
                    description TEXT
                );
                CREATE TABLE dim_invoice (
                    invoice_no TEXT PRIMARY KEY,
                    customer_id TEXT REFERENCES dim_customer(customer_id),
                    invoice_date TEXT NOT NULL,
                    country TEXT,
                    is_cancellation INTEGER NOT NULL CHECK (is_cancellation IN (0, 1))
                );
                CREATE TABLE fact_sales_line (
                    line_id INTEGER PRIMARY KEY,
                    invoice_no TEXT NOT NULL REFERENCES dim_invoice(invoice_no),
                    product_id TEXT NOT NULL REFERENCES dim_product(product_id),
                    quantity REAL NOT NULL,
                    unit_price_gbp REAL NOT NULL,
                    line_total_gbp REAL NOT NULL
                );
                CREATE TABLE dataset_metadata (
                    dataset_name TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    doi TEXT NOT NULL,
                    license TEXT NOT NULL,
                    attribution TEXT NOT NULL,
                    imported_at_utc TEXT NOT NULL,
                    archive_sha256 TEXT NOT NULL,
                    transaction_line_count INTEGER NOT NULL,
                    customer_count INTEGER NOT NULL,
                    product_count INTEGER NOT NULL,
                    invoice_count INTEGER NOT NULL,
                    rows_without_customer_id INTEGER NOT NULL,
                    first_transaction_date TEXT NOT NULL,
                    last_transaction_date TEXT NOT NULL
                );
                """
            )
            customers.to_sql("dim_customer", connection, if_exists="append", index=False)
            products.to_sql("dim_product", connection, if_exists="append", index=False)
            invoices.to_sql("dim_invoice", connection, if_exists="append", index=False)
            sales_lines.to_sql("fact_sales_line", connection, if_exists="append", index=False)
            metadata.to_sql(
                "dataset_metadata",
                connection,
                if_exists="append",
                index=False,
            )
            connection.execute(
                "CREATE INDEX idx_invoice_customer_date "
                "ON dim_invoice (customer_id, invoice_date)"
            )
            connection.execute(
                "CREATE INDEX idx_sales_line_invoice "
                "ON fact_sales_line (invoice_no)"
            )
            connection.execute(
                "CREATE INDEX idx_sales_line_product "
                "ON fact_sales_line (product_id)"
            )
        temporary_path.replace(database_path)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise


def import_dataset(archive_path: Path, database_path: Path) -> dict[str, int | str]:
    if not archive_path.is_file():
        download_archive(archive_path)
    frame = _read_archive(archive_path)
    transactions, customers = prepare_dataset(frame)
    _write_database(transactions, customers, archive_path, database_path)
    return {
        "transaction_lines": len(transactions),
        "customers": len(customers),
        "products": int(transactions["stock_code"].nunique()),
        "invoices": int(transactions["invoice_no"].nunique()),
        "rows_without_customer_id": int(transactions["customer_id"].isna().sum()),
        "database": str(database_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="UCI Online Retail verisini ayrı bir benchmark SQLite ambarına aktarır."
    )
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    args = parser.parse_args()

    result = import_dataset(args.archive, args.database)
    print(
        "Benchmark yüklendi: "
        f"{result['transaction_lines']} satış satırı, "
        f"{result['customers']} müşteri, {result['products']} ürün, "
        f"{result['invoices']} fatura, "
        f"{result['rows_without_customer_id']} müşterisi eşleşmeyen satır."
    )
    print(f"Ayrı SQLite ambarı: {result['database']}")


if __name__ == "__main__":
    main()
