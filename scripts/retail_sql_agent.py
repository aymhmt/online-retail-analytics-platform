from __future__ import annotations

import re
import sqlite3
import time

from api.services.warehouse import WAREHOUSE_PATH

MAX_ROWS = 200
TIMEOUT_SECONDS = 5
ENUM_COLUMNS = {
    "dim_invoice": ("country", "is_cancellation"),
    "dim_product": ("product_id",),
}

SCHEMA_DOC = """
SQLite perakende veri ambarı:

dim_customer(customer_id, country)
dim_product(product_id, description)
dim_invoice(invoice_no, customer_id, invoice_date, country, is_cancellation)
fact_sales_line(line_id, invoice_no, product_id, quantity, unit_price_gbp, line_total_gbp)
dataset_metadata(dataset_name, source_url, doi, license, attribution, imported_at_utc,
                 archive_sha256, transaction_line_count, customer_count, product_count,
                 invoice_count, rows_without_customer_id, first_transaction_date,
                 last_transaction_date)

İlişkiler:
- fact_sales_line.invoice_no -> dim_invoice.invoice_no
- fact_sales_line.product_id -> dim_product.product_id
- dim_invoice.customer_id -> dim_customer.customer_id (NULL olabilir)

Kurallar:
- Yalnızca tek bir SELECT veya WITH ... SELECT sorgusu üret.
- Satış hesabında dim_invoice.is_cancellation = 0 kullan.
- Net satış, iptal olmayan faturadaki line_total_gbp değerlerinin toplamıdır.
  Negatif satırlar iade/geri ödeme etkisidir; silme veya mutlak değere çevirme.
- Brüt satış pozitif line_total_gbp toplamıdır; muhasebeleştirilmiş gelir değildir.
- Müşteri numaraları pseudonimdir; ad, e-posta veya telefon alanı yoktur.
- Tarihler ISO metnidir; SQLite date() ve strftime() işlevlerini kullan.
- Sonuçları sıralı ve sınırlı döndür.
- SQL dışında açıklama üretme.
""".strip()


def _authorizer(action, arg1, arg2, database_name, source):
    allowed = {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
        sqlite3.SQLITE_RECURSIVE,
    }
    return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY


def _connect() -> sqlite3.Connection:
    if not WAREHOUSE_PATH.is_file():
        raise FileNotFoundError(f"Perakende veri ambarı bulunamadı: {WAREHOUSE_PATH}")
    connection = sqlite3.connect(
        f"{WAREHOUSE_PATH.resolve().as_uri()}?mode=ro",
        uri=True,
    )
    connection.set_authorizer(_authorizer)
    return connection


def _clean_sql(text: str) -> str:
    cleaned = re.sub(r"^```(?:sql)?", "", text.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"```$", "", cleaned, flags=re.MULTILINE).strip()
    return cleaned.rstrip(";").strip()


def _validate(sql: str) -> None:
    if ";" in sql:
        raise ValueError("Birden fazla SQL ifadesine izin verilmez.")
    if not re.match(r"^\s*(select|with)\b", sql, re.IGNORECASE):
        raise ValueError("Yalnızca SELECT sorgularına izin verilir.")


def _enum_hints() -> str:
    lines = []
    with _connect() as connection:
        for table, columns in ENUM_COLUMNS.items():
            for column in columns:
                values = [
                    str(row[0])
                    for row in connection.execute(
                        f'SELECT DISTINCT "{column}" FROM "{table}" '
                        f'WHERE "{column}" IS NOT NULL LIMIT 30'
                    ).fetchall()
                ]
                lines.append(f"- {table}.{column}: {values}")
    return "Mevcut kategorik değerler:\n" + "\n".join(lines)


def run_query(sql: str):
    _validate(sql)
    deadline = time.monotonic() + TIMEOUT_SECONDS
    with _connect() as connection:
        connection.set_progress_handler(
            lambda: int(time.monotonic() > deadline),
            10_000,
        )
        cursor = connection.execute(
            f"SELECT * FROM ({sql}) LIMIT {MAX_ROWS}"
        )
        columns = [item[0] for item in cursor.description]
        return columns, cursor.fetchall()


class SQLAgent:
    def __init__(self, llm):
        self.llm = llm
        self.system = SCHEMA_DOC + "\n\n" + _enum_hints()

    def generate_sql(
        self,
        question: str,
        error: str | None = None,
        previous_sql: str | None = None,
    ) -> str:
        user = f"Soru: {question}"
        if error:
            user += (
                f"\n\nÖnceki sorgu hata verdi.\nSQL: {previous_sql}\n"
                f"Hata: {error}\nSorguyu düzelt."
            )
        return _clean_sql(self.llm(self.system, user))

    def ask(self, question: str) -> dict:
        sql = self.generate_sql(question)
        try:
            columns, rows = run_query(sql)
        except (sqlite3.Error, ValueError) as error:
            sql = self.generate_sql(question, error=str(error), previous_sql=sql)
            columns, rows = run_query(sql)
        preview = [dict(zip(columns, row)) for row in rows[:50]]
        answer = self.llm(
            "Türkçe, kısa ve net bir perakende veri analistisin. "
            "Yalnızca verilen sorgu sonucuna dayan; sayı uydurma.",
            f"Soru: {question}\nSQL: {sql}\nSonuç: {preview}",
        )
        return {"sql": sql, "kolonlar": columns, "satirlar": rows, "cevap": answer}
