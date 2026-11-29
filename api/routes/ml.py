from fastapi import APIRouter, HTTPException, Query

from ml.anomaly.service import detect_transaction_anomalies
from ml.churn.service import score_churn_risk
from ml.forecasting.service import forecast_metric
from ml.segmentation.service import segment_customers

router = APIRouter(prefix="/ml", tags=["ml-analyst"])
WAREHOUSE_UNAVAILABLE = "Veri ambarı kullanılamıyor."
ML_DEPENDENCY_MISSING = "scikit-learn veya numpy kurulu değil."


@router.get(
    "/transactions/anomalies",
    responses={
        422: {"description": "Anomali taraması için yeterli işlem verisi yok."},
        502: {"description": "Anomali taraması tamamlanamadı."},
        503: {"description": "Veri ambarı veya ML bağımlılığı kullanılamıyor."},
    },
)
def get_transaction_anomalies(limit: int = Query(default=10, ge=1, le=500)):
    try:
        return detect_transaction_anomalies(limit=limit)
    except OSError:
        raise HTTPException(status_code=503, detail="Veri ambarı kullanılamıyor.") from None
    except ImportError:
        raise HTTPException(status_code=503, detail="scikit-learn kurulu değil.") from None
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception:
        raise HTTPException(status_code=502, detail="Anomali taraması başarısız oldu.") from None


@router.get(
    "/segments",
    responses={
        422: {"description": "Segmentasyon için yeterli müşteri yok."},
        503: {"description": "Veri ambarı veya ML bağımlılığı kullanılamıyor."},
    },
)
def get_customer_segments(clusters: int = Query(default=4, ge=2, le=6)):
    try:
        return segment_customers(clusters=clusters)
    except OSError:
        raise HTTPException(status_code=503, detail=WAREHOUSE_UNAVAILABLE) from None
    except ImportError:
        raise HTTPException(status_code=503, detail=ML_DEPENDENCY_MISSING) from None
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get(
    "/churn",
    responses={
        422: {"description": "Churn proxy analizi için yeterli veri yok."},
        503: {"description": "Veri ambarı veya ML bağımlılığı kullanılamıyor."},
    },
)
def get_churn_risk(limit: int = Query(default=2000, ge=1, le=5000)):
    try:
        return score_churn_risk(limit=limit)
    except OSError:
        raise HTTPException(status_code=503, detail=WAREHOUSE_UNAVAILABLE) from None
    except ImportError:
        raise HTTPException(status_code=503, detail=ML_DEPENDENCY_MISSING) from None
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get(
    "/forecast",
    responses={
        422: {"description": "Desteklenmeyen metrik veya yetersiz geçmiş dönem."},
        503: {"description": "Veri ambarı veya ML bağımlılığı kullanılamıyor."},
    },
)
def get_forecast(
    metric: str = "transaction_volume",
    horizon: int = Query(default=3, ge=1, le=12),
):
    try:
        return forecast_metric(metric=metric, horizon=horizon)
    except OSError:
        raise HTTPException(status_code=503, detail=WAREHOUSE_UNAVAILABLE) from None
    except ImportError:
        raise HTTPException(status_code=503, detail=ML_DEPENDENCY_MISSING) from None
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error