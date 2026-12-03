from fastapi import APIRouter, HTTPException, Query

from ml.retail.service import (
    detect_sales_outliers,
    forecast_sales,
    score_customer_inactivity,
    segment_customers,
)

router = APIRouter(prefix="/ml", tags=["retail-ml"])


def _run(operation, *args, **kwargs):
    try:
        return operation(*args, **kwargs)
    except FileNotFoundError:
        raise HTTPException(status_code=503, detail="Perakende veri ambarı kullanılamıyor.") from None
    except ImportError:
        raise HTTPException(status_code=503, detail="ML bağımlılıkları kurulu değil.") from None
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/customer-inactivity")
def read_customer_inactivity(limit: int = Query(default=200, ge=1, le=5000)):
    return _run(score_customer_inactivity, limit=limit)


@router.get("/customer-segments")
def read_customer_segments(clusters: int | None = Query(default=None, ge=2, le=6)):
    return _run(segment_customers, clusters=clusters)


@router.get("/sales-outliers")
def read_sales_outliers(limit: int = Query(default=50, ge=1, le=500)):
    return _run(detect_sales_outliers, limit=limit)


@router.get("/forecast")
def read_sales_forecast(
    metric: str = "net_sales_gbp",
    horizon: int = Query(default=3, ge=1, le=12),
):
    return _run(forecast_sales, metric=metric, horizon=horizon)
