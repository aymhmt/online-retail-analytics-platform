from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from api.services.retail_analytics import (
    get_country_sales,
    get_customer_profile,
    get_monthly_sales,
    get_recent_invoices,
    get_retail_kpis,
    get_top_products,
    list_retail_customers,
)

router = APIRouter(tags=["retail-analytics"])


@router.get("/analytics/kpis")
def read_retail_kpis():
    return get_retail_kpis()


@router.get("/analytics/sales/monthly")
def read_monthly_sales():
    return get_monthly_sales()


@router.get("/analytics/sales/by-country")
def read_country_sales(limit: Annotated[int, Query(ge=1, le=100)] = 20):
    try:
        return get_country_sales(limit=limit)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/analytics/products/top")
def read_top_products(limit: Annotated[int, Query(ge=1, le=100)] = 20):
    try:
        return get_top_products(limit=limit)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/analytics/invoices/recent")
def read_recent_invoices(limit: Annotated[int, Query(ge=1, le=100)] = 50):
    from api.services.retail_analytics import get_recent_invoices

    try:
        return get_recent_invoices(limit=limit)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/customers")
def read_customers(
    search: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    try:
        return list_retail_customers(search=search, limit=limit, offset=offset)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/customers/{customer_id}")
def read_customer(customer_id: str):
    customer = get_customer_profile(customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Müşteri bulunamadı.")
    return customer


@router.get("/products")
def read_products(
    search: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    from api.services.warehouse import connect_warehouse

    if offset < 0:
        raise HTTPException(status_code=422, detail="offset negatif olamaz.")
    pattern = f"%{search.strip()}%" if search and search.strip() else None
    with connect_warehouse() as connection:
        total = connection.execute(
            """
            SELECT COUNT(*) FROM dim_product
            WHERE (? IS NULL OR product_id LIKE ? OR description LIKE ?)
            """,
            (pattern, pattern, pattern),
        ).fetchone()[0]
        items = connection.execute(
            """
            SELECT p.product_id, p.description,
                   COUNT(DISTINCT CASE WHEN i.is_cancellation = 0 THEN i.invoice_no END) AS order_count,
                   SUM(CASE WHEN i.is_cancellation = 0 AND s.quantity > 0
                       THEN s.quantity ELSE 0 END) AS units_sold,
                   ROUND(SUM(CASE WHEN i.is_cancellation = 0
                       THEN s.line_total_gbp ELSE 0 END), 2) AS net_sales_gbp
            FROM dim_product p
            LEFT JOIN fact_sales_line s ON s.product_id = p.product_id
            LEFT JOIN dim_invoice i ON i.invoice_no = s.invoice_no
            WHERE (? IS NULL OR p.product_id LIKE ? OR p.description LIKE ?)
            GROUP BY p.product_id, p.description
            ORDER BY net_sales_gbp DESC, p.product_id
            LIMIT ? OFFSET ?
            """,
            (pattern, pattern, pattern, limit, offset),
        ).fetchall()
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [dict(row) for row in items],
    }


@router.get("/invoices")
def read_invoices(limit: Annotated[int, Query(ge=1, le=100)] = 50):
    try:
        return get_recent_invoices(limit=limit)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
