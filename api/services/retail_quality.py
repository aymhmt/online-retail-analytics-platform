from __future__ import annotations

from datetime import datetime, timezone

from api.services.warehouse import connect_warehouse

TABLE_CHECKS = (
    (
        "dim_customer",
        "Müşteri numarası tekil olmalı",
        "SELECT COUNT(*) FROM dim_customer WHERE customer_id IS NULL OR TRIM(customer_id) = ''",
    ),
    (
        "dim_product",
        "Ürün kodu tekil olmalı",
        "SELECT COUNT(*) FROM dim_product WHERE product_id IS NULL OR TRIM(product_id) = ''",
    ),
    (
        "dim_invoice",
        "Fatura numarası, tarih ve iptal durumu geçerli olmalı",
        """
        SELECT COUNT(*) FROM dim_invoice
        WHERE invoice_no IS NULL OR TRIM(invoice_no) = ''
           OR date(invoice_date) IS NULL
           OR is_cancellation NOT IN (0, 1)
           OR (invoice_no LIKE 'C%' AND is_cancellation != 1)
        """,
    ),
    (
        "fact_sales_line",
        "Satış satırı boyutlara bağlı, tutarları sonlu ve hesaplanabilir olmalı",
        """
        SELECT COUNT(*) FROM fact_sales_line s
        LEFT JOIN dim_invoice i ON i.invoice_no = s.invoice_no
        LEFT JOIN dim_product p ON p.product_id = s.product_id
        WHERE s.line_id IS NULL OR i.invoice_no IS NULL OR p.product_id IS NULL
           OR s.quantity IS NULL OR s.unit_price_gbp IS NULL OR s.line_total_gbp IS NULL
           OR ABS(s.line_total_gbp - (s.quantity * s.unit_price_gbp)) > 0.000001
        """,
    ),
    (
        "dataset_metadata",
        "Kaynak, DOI, lisans ve dosya özeti bulunmalı",
        """
        SELECT COUNT(*) FROM dataset_metadata
        WHERE dataset_name IS NULL OR source_url IS NULL OR doi IS NULL
           OR license IS NULL OR attribution IS NULL OR archive_sha256 IS NULL
        """,
    ),
)


def build_data_quality_report(connection, sample_limit: int = 8) -> dict:
    if not 1 <= sample_limit <= 25:
        raise ValueError("sample_limit 1-25 arasında olmalıdır.")
    available = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    missing = {table for table, _, _ in TABLE_CHECKS}.difference(available)
    if missing:
        raise RuntimeError(f"Perakende veri ambarı tabloları eksik: {', '.join(sorted(missing))}")

    tables = []
    for table, description, validation_sql in TABLE_CHECKS:
        total = connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        invalid = connection.execute(validation_sql).fetchone()[0]
        duplicate_count = 0
        key = {
            "dim_customer": "customer_id",
            "dim_product": "product_id",
            "dim_invoice": "invoice_no",
            "fact_sales_line": "line_id",
            "dataset_metadata": None,
        }[table]
        if key:
            duplicate_count = connection.execute(
                f"""
                SELECT COALESCE(SUM(key_count - 1), 0)
                FROM (
                    SELECT COUNT(*) AS key_count
                    FROM "{table}"
                    GROUP BY "{key}"
                    HAVING COUNT(*) > 1
                )
                """
            ).fetchone()[0]
        samples = []
        if invalid and table == "fact_sales_line":
            samples = [
                dict(row)
                for row in connection.execute(
                    """
                    SELECT s.line_id, s.invoice_no, s.product_id
                    FROM fact_sales_line s
                    LEFT JOIN dim_invoice i ON i.invoice_no = s.invoice_no
                    LEFT JOIN dim_product p ON p.product_id = s.product_id
                    WHERE s.line_id IS NULL OR i.invoice_no IS NULL OR p.product_id IS NULL
                       OR s.quantity IS NULL OR s.unit_price_gbp IS NULL
                       OR s.line_total_gbp IS NULL
                       OR ABS(s.line_total_gbp - (s.quantity * s.unit_price_gbp)) > 0.000001
                    LIMIT ?
                    """,
                    (sample_limit,),
                ).fetchall()
            ]
        tables.append(
            {
                "table": table,
                "description": description,
                "total_records": total,
                "invalid_records": invalid,
                "duplicates": duplicate_count,
                "quality_score": (
                    round(100 * max(total - invalid - duplicate_count, 0) / total, 2)
                    if total
                    else 100.0
                ),
                "sample_issues": samples,
            }
        )

    total_records = sum(item["total_records"] for item in tables)
    invalid_records = sum(item["invalid_records"] for item in tables)
    duplicate_records = sum(item["duplicates"] for item in tables)
    quality_issues = invalid_records + duplicate_records
    integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "total_records": total_records,
        "invalid_records": invalid_records,
        "duplicate_records": duplicate_records,
        "quality_issues": quality_issues,
        "quality_score": (
            round(
                100 * max(total_records - quality_issues, 0) / total_records,
                2,
            )
            if total_records
            else 100.0
        ),
        "sqlite_integrity": integrity,
        "tables": tables,
    }


def get_data_quality_report(sample_limit: int = 8) -> dict:
    with connect_warehouse() as connection:
        return build_data_quality_report(connection, sample_limit=sample_limit)
