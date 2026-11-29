from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from api.services.governance import (
    get_customer_360,
    get_data_catalog,
    get_data_lineage,
    get_monthly_revenue,
    list_accounts,
    list_customers,
    update_customer_risk_status,
    update_transaction_risk_status,
)
from api.services.platform import get_data_source_status, get_system_status, get_warehouse_overview

router = APIRouter(tags=["governance-and-customers"])


class RiskReviewPayload(BaseModel):
    status: str
    reviewer: str | None = None
    note: str | None = None


@router.post(
    "/risk/customers/{customer_id}/status",
    responses={422: {"description": "Risk durumu geçersiz."}},
)
def update_customer_status(customer_id: int, payload: RiskReviewPayload):
    try:
        return update_customer_risk_status(customer_id, payload.status, reviewer=payload.reviewer, note=payload.note)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post(
    "/risk/transactions/{transaction_id}/status",
    responses={422: {"description": "Risk durumu geçersiz."}},
)
def update_transaction_status(transaction_id: int, payload: RiskReviewPayload):
    try:
        return update_transaction_risk_status(transaction_id, payload.status, reviewer=payload.reviewer, note=payload.note)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/data-sources")
def read_data_sources():
    return get_data_source_status()


@router.get("/data-warehouse")
def read_data_warehouse():
    return get_warehouse_overview()


@router.get("/system/health")
def read_system_health():
    return get_system_status()


@router.get("/accounts", responses={422: {"description": "Sayfalama parametreleri geçersiz."}})
def read_accounts(
    search: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    try:
        return list_accounts(search=search, limit=limit, offset=offset)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/revenue")
def read_revenue():
    return {"definition": "Pozitif işlem tutarları gelir proxy’si olarak toplanmıştır; muhasebeleştirilmiş gelir değildir.", "monthly": get_monthly_revenue()}


@router.get("/lineage")
def read_lineage():
    return get_data_lineage()


@router.get("/catalog")
def read_catalog():
    return get_data_catalog()


@router.get(
    "/customers",
    responses={422: {"description": "limit 1-100 arasında ve offset negatif olmayan bir değer olmalıdır."}},
)
def read_customers(
    search: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    try:
        return list_customers(search=search, limit=limit, offset=offset)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get(
    "/customers/{customer_id}/360",
    responses={404: {"description": "Müşteri bulunamadı."}},
)
def read_customer_360(customer_id: int):
    result = get_customer_360(customer_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Müşteri bulunamadı.")
    return result