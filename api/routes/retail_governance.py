from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from api.services.platform import (
    get_data_source_status,
    get_retail_catalog,
    get_retail_lineage,
    get_system_status,
    get_warehouse_overview,
)
from api.services.retail_quality import get_data_quality_report
from api.services.platform_logs import list_request_logs

router = APIRouter(tags=["retail-governance"])


@router.get("/data-quality")
def read_data_quality(sample_limit: Annotated[int, Query(ge=1, le=25)] = 8):
    try:
        return get_data_quality_report(sample_limit=sample_limit)
    except FileNotFoundError:
        raise HTTPException(status_code=503, detail="Perakende veri ambarı kullanılamıyor.") from None
    except RuntimeError as error:
        raise HTTPException(status_code=500, detail=str(error)) from error


@router.get("/catalog")
def read_catalog():
    return get_retail_catalog()


@router.get("/lineage")
def read_lineage():
    return get_retail_lineage()


@router.get("/data-sources")
def read_data_sources():
    return get_data_source_status()


@router.get("/data-warehouse")
def read_data_warehouse():
    return get_warehouse_overview()


@router.get("/system/health")
def read_system_health():
    return get_system_status()


@router.get("/logs")
def read_logs(
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
    status_code: Annotated[int | None, Query(ge=100, le=599)] = None,
):
    try:
        return list_request_logs(limit=limit, offset=offset, status_code=status_code)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
