from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from api.services.data_quality import get_data_quality_report
from api.services.etl_monitoring import list_etl_runs
from api.services.platform_logs import list_request_logs

router = APIRouter(tags=["data-operations"])


@router.get(
    "/data-quality",
    responses={
        500: {"description": "Veri kalite raporu oluşturulamadı."},
        503: {"description": "Veri ambarı kullanılamıyor."},
    },
)
def read_data_quality(sample_limit: Annotated[int, Query(ge=1, le=25)] = 8):
    try:
        return get_data_quality_report(sample_limit=sample_limit)
    except FileNotFoundError:
        raise HTTPException(status_code=503, detail="Veri ambarı kullanılamıyor.") from None
    except RuntimeError as error:
        raise HTTPException(status_code=500, detail=str(error)) from error


@router.get(
    "/etl/runs",
    responses={422: {"description": "limit 1 ile 100 arasında olmalıdır."}},
)
def read_etl_runs(limit: Annotated[int, Query(ge=1, le=100)] = 25):
    try:
        return {"runs": list_etl_runs(limit=limit)}
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/logs", responses={422: {"description": "Sayfalama/status filtresi geçersiz."}})
def read_logs(
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
    status_code: Annotated[int | None, Query(ge=100, le=599)] = None,
):
    try:
        return list_request_logs(limit=limit, offset=offset, status_code=status_code)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/kpis")
def read_kpis_alias():
    from api.routes.analytics import get_kpis
    return get_kpis()


@router.get("/transactions")
def read_transactions_alias(limit: Annotated[int, Query(ge=1, le=100)] = 50):
    from api.routes.analytics import get_recent_transactions
    return get_recent_transactions(limit=limit)


@router.get("/expenses")
def read_expenses_alias():
    from api.routes.analytics import get_expenses_by_department
    return get_expenses_by_department()


@router.get("/segments", responses={422: {"description": "Segment sayısı veya veri girdisi geçersiz."}})
def read_segments_alias(clusters: Annotated[int, Query(ge=2, le=6)] = 4):
    from ml.segmentation.service import segment_customers
    try:
        return segment_customers(clusters=clusters)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/churn", responses={422: {"description": "Churn proxy modeli için yeterli veri yok."}})
def read_churn_alias(limit: Annotated[int, Query(ge=1, le=500)] = 100):
    from ml.churn.service import score_churn_risk
    try:
        return score_churn_risk(limit=limit)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/anomalies", responses={422: {"description": "Anomali taraması için yeterli işlem yok."}})
def read_anomalies_alias(limit: Annotated[int, Query(ge=1, le=500)] = 10):
    from ml.anomaly.service import detect_transaction_anomalies
    try:
        return detect_transaction_anomalies(limit=limit)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/forecast", responses={422: {"description": "Tahmin girdisi geçersiz veya yetersiz."}})
def read_forecast_alias(
    metric: str = "transaction_volume",
    horizon: Annotated[int, Query(ge=1, le=12)] = 3,
):
    from ml.forecasting.service import forecast_metric
    try:
        return forecast_metric(metric=metric, horizon=horizon)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error