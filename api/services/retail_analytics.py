from __future__ import annotations

from api.services.warehouse import connect_warehouse


def _customer_feature_sql() -> str:
    return """
        WITH reference_date AS (
            SELECT MAX(date(invoice_date)) AS as_of_date FROM dim_invoice
        ), customer_activity AS (
            SELECT i.customer_id,
                   COUNT(DISTINCT CASE WHEN i.is_cancellation = 0 THEN i.invoice_no END) AS order_count,
                   COUNT(DISTINCT CASE WHEN i.is_cancellation = 1 THEN i.invoice_no END) AS cancelled_invoice_count,
                   SUM(CASE
                       WHEN i.is_cancellation = 0 AND s.line_total_gbp > 0
                       THEN s.line_total_gbp ELSE 0 END) AS gross_sales_gbp,
                   SUM(CASE
                       WHEN i.is_cancellation = 0
                       THEN s.line_total_gbp ELSE 0 END) AS net_sales_gbp,
                   SUM(CASE
                       WHEN i.is_cancellation = 0 AND s.quantity > 0
                       THEN s.quantity ELSE 0 END) AS units_sold,
                   SUM(CASE
                       WHEN i.is_cancellation = 0 AND s.quantity < 0
                       THEN -s.quantity ELSE 0 END) AS returned_units,
                   MAX(CASE WHEN i.is_cancellation = 0
                       THEN date(i.invoice_date) END) AS last_purchase_date
            FROM dim_invoice i
            LEFT JOIN fact_sales_line s ON s.invoice_no = i.invoice_no
            WHERE i.customer_id IS NOT NULL
            GROUP BY i.customer_id
        )
        SELECT c.customer_id,
               c.country,
               COALESCE(a.order_count, 0) AS order_count,
               COALESCE(a.cancelled_invoice_count, 0) AS cancelled_invoice_count,
               ROUND(COALESCE(a.gross_sales_gbp, 0), 2) AS gross_sales_gbp,
               ROUND(COALESCE(a.net_sales_gbp, 0), 2) AS net_sales_gbp,
               COALESCE(a.units_sold, 0) AS units_sold,
               COALESCE(a.returned_units, 0) AS returned_units,
               a.last_purchase_date,
               reference_date.as_of_date,
               CASE WHEN a.last_purchase_date IS NULL THEN NULL
                    ELSE CAST(julianday(reference_date.as_of_date)
                              - julianday(a.last_purchase_date) AS INTEGER)
               END AS recency_days
        FROM dim_customer c
        CROSS JOIN reference_date
        LEFT JOIN customer_activity a ON a.customer_id = c.customer_id
    """


def get_retail_kpis() -> dict:
    with connect_warehouse() as connection:
        row = connection.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM dim_customer) AS customer_count,
                (SELECT COUNT(*) FROM dim_product) AS product_count,
                (SELECT COUNT(*) FROM dim_invoice WHERE is_cancellation = 0) AS order_count,
                (SELECT COUNT(*) FROM fact_sales_line) AS sales_line_count,
                (SELECT COUNT(*) FROM dim_invoice WHERE is_cancellation = 1) AS cancelled_invoice_count,
                (SELECT ROUND(COALESCE(SUM(CASE
                    WHEN i.is_cancellation = 0 AND s.line_total_gbp > 0
                    THEN s.line_total_gbp ELSE 0 END), 0), 2)
                 FROM fact_sales_line s JOIN dim_invoice i USING (invoice_no)) AS gross_sales_gbp,
                (SELECT ROUND(COALESCE(SUM(CASE
                    WHEN i.is_cancellation = 0
                    THEN s.line_total_gbp ELSE 0 END), 0), 2)
                 FROM fact_sales_line s JOIN dim_invoice i USING (invoice_no)) AS net_sales_gbp,
                (SELECT ROUND(COALESCE(SUM(CASE
                    WHEN i.is_cancellation = 0 AND s.line_total_gbp < 0
                    THEN -s.line_total_gbp ELSE 0 END), 0), 2)
                 FROM fact_sales_line s JOIN dim_invoice i USING (invoice_no)) AS returned_sales_gbp,
                (SELECT MIN(date(invoice_date)) FROM dim_invoice) AS first_invoice_date,
                (SELECT MAX(date(invoice_date)) FROM dim_invoice) AS last_invoice_date,
                (SELECT imported_at_utc FROM dataset_metadata LIMIT 1) AS warehouse_loaded_at_utc,
                (SELECT COUNT(*) FROM fact_sales_line s
                    JOIN dim_invoice i USING (invoice_no)
                    WHERE i.customer_id IS NULL) AS lines_without_customer_id
            """
        ).fetchone()
    return {**dict(row), "currency": "GBP"}


def get_monthly_sales() -> list[dict]:
    with connect_warehouse() as connection:
        rows = connection.execute(
            """
            SELECT strftime('%Y-%m', i.invoice_date) AS month,
                   COUNT(DISTINCT i.invoice_no) AS order_count,
                   COUNT(s.line_id) AS sales_line_count,
                   ROUND(SUM(CASE WHEN s.line_total_gbp > 0
                       THEN s.line_total_gbp ELSE 0 END), 2) AS gross_sales_gbp,
                   ROUND(SUM(s.line_total_gbp), 2) AS net_sales_gbp,
                   ROUND(SUM(CASE WHEN s.line_total_gbp < 0
                       THEN -s.line_total_gbp ELSE 0 END), 2) AS returned_sales_gbp
            FROM dim_invoice i
            JOIN fact_sales_line s USING (invoice_no)
            WHERE i.is_cancellation = 0
            GROUP BY month
            ORDER BY month
            """
        ).fetchall()
    return [dict(row) for row in rows]


def get_country_sales(limit: int = 20) -> list[dict]:
    if not 1 <= limit <= 100:
        raise ValueError("limit 1 ile 100 arasında olmalıdır.")
    with connect_warehouse() as connection:
        rows = connection.execute(
            """
            SELECT COALESCE(NULLIF(TRIM(i.country), ''), 'Unknown') AS country,
                   COUNT(DISTINCT i.invoice_no) AS order_count,
                   COUNT(DISTINCT i.customer_id) AS customer_count,
                   ROUND(SUM(CASE WHEN s.line_total_gbp > 0
                       THEN s.line_total_gbp ELSE 0 END), 2) AS gross_sales_gbp,
                   ROUND(SUM(s.line_total_gbp), 2) AS net_sales_gbp
            FROM dim_invoice i
            JOIN fact_sales_line s USING (invoice_no)
            WHERE i.is_cancellation = 0
            GROUP BY country
            ORDER BY net_sales_gbp DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_top_products(limit: int = 20) -> list[dict]:
    if not 1 <= limit <= 100:
        raise ValueError("limit 1 ile 100 arasında olmalıdır.")
    with connect_warehouse() as connection:
        rows = connection.execute(
            """
            SELECT p.product_id, p.description,
                   COUNT(DISTINCT i.invoice_no) AS order_count,
                   SUM(CASE WHEN s.quantity > 0 THEN s.quantity ELSE 0 END) AS units_sold,
                   SUM(CASE WHEN s.quantity < 0 THEN -s.quantity ELSE 0 END) AS returned_units,
                   ROUND(SUM(CASE WHEN s.line_total_gbp > 0
                       THEN s.line_total_gbp ELSE 0 END), 2) AS gross_sales_gbp,
                   ROUND(SUM(s.line_total_gbp), 2) AS net_sales_gbp
            FROM dim_product p
            JOIN fact_sales_line s ON s.product_id = p.product_id
            JOIN dim_invoice i ON i.invoice_no = s.invoice_no
            WHERE i.is_cancellation = 0
            GROUP BY p.product_id, p.description
            ORDER BY net_sales_gbp DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def list_retail_customers(
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict:
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError("limit 1-100 arasında, offset 0 veya daha büyük olmalıdır.")
    pattern = f"%{search.strip()}%" if search and search.strip() else None
    query = _customer_feature_sql()
    with connect_warehouse() as connection:
        total = connection.execute(
            f"SELECT COUNT(*) FROM ({query}) WHERE (? IS NULL OR customer_id LIKE ? OR country LIKE ?)",
            (pattern, pattern, pattern),
        ).fetchone()[0]
        rows = connection.execute(
            f"""
            SELECT * FROM ({query})
            WHERE (? IS NULL OR customer_id LIKE ? OR country LIKE ?)
            ORDER BY net_sales_gbp DESC, customer_id
            LIMIT ? OFFSET ?
            """,
            (pattern, pattern, pattern, limit, offset),
        ).fetchall()
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "as_of_date": rows[0]["as_of_date"] if rows else get_retail_kpis()["last_invoice_date"],
        "items": [dict(row) for row in rows],
    }


def get_all_customer_features() -> list[dict]:
    with connect_warehouse() as connection:
        rows = connection.execute(
            f"SELECT * FROM ({_customer_feature_sql()}) ORDER BY customer_id"
        ).fetchall()
    return [dict(row) for row in rows]


def get_customer_profile(customer_id: str) -> dict | None:
    query = _customer_feature_sql()
    with connect_warehouse() as connection:
        customer = connection.execute(
            f"SELECT * FROM ({query}) WHERE customer_id = ?",
            (str(customer_id),),
        ).fetchone()
        if customer is None:
            return None
        orders = connection.execute(
            """
            SELECT i.invoice_no, i.invoice_date, i.is_cancellation,
                   COUNT(s.line_id) AS line_count,
                   ROUND(SUM(s.line_total_gbp), 2) AS net_total_gbp
            FROM dim_invoice i
            JOIN fact_sales_line s USING (invoice_no)
            WHERE i.customer_id = ?
            GROUP BY i.invoice_no
            ORDER BY i.invoice_date DESC, i.invoice_no
            LIMIT 20
            """,
            (str(customer_id),),
        ).fetchall()
    return {"customer": dict(customer), "recent_invoices": [dict(row) for row in orders]}


def get_recent_invoices(limit: int = 50) -> list[dict]:
    if not 1 <= limit <= 100:
        raise ValueError("limit 1 ile 100 arasında olmalıdır.")
    with connect_warehouse() as connection:
        rows = connection.execute(
            """
            SELECT i.invoice_no, i.invoice_date, i.customer_id, i.country,
                   i.is_cancellation,
                   COUNT(s.line_id) AS line_count,
                   ROUND(SUM(s.line_total_gbp), 2) AS invoice_total_gbp
            FROM dim_invoice i
            JOIN fact_sales_line s USING (invoice_no)
            GROUP BY i.invoice_no
            ORDER BY i.invoice_date DESC, i.invoice_no DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]
