from __future__ import annotations

import math
from datetime import datetime

import numpy as np
from sklearn.linear_model import LinearRegression

from api.services.warehouse import fetch_all

FORECAST_HORIZON = 3
MINIMUM_MONTHS = 6

METRIC_QUERIES = {
    "transaction_volume": """
        SELECT strftime('%Y-%m', islem_tarihi) AS month,
               SUM(ABS(CASE WHEN typeof(tutar) IN ('integer','real') THEN tutar ELSE 0 END)) AS value
        FROM fact_islem
        WHERE strftime('%Y-%m', islem_tarihi) IS NOT NULL
        GROUP BY month ORDER BY month
    """,
    "revenue_proxy": """
        SELECT strftime('%Y-%m', islem_tarihi) AS month,
               SUM(CASE WHEN typeof(tutar) IN ('integer','real') AND tutar > 0 THEN tutar ELSE 0 END) AS value
        FROM fact_islem
        WHERE strftime('%Y-%m', islem_tarihi) IS NOT NULL
        GROUP BY month ORDER BY month
    """,
    "expenses": """
        SELECT strftime('%Y-%m', tarih) AS month, SUM(tutar) AS value
        FROM fact_gider
        WHERE tutar_gecerli_mi = 1 AND tarih_gecerli_mi = 1
          AND strftime('%Y-%m', tarih) IS NOT NULL
        GROUP BY month ORDER BY month
    """,
}


def _next_month(month: str, offset: int) -> str:
    year, month_number = (int(part) for part in month.split("-"))
    absolute_month = year * 12 + month_number - 1 + offset
    return f"{absolute_month // 12:04d}-{absolute_month % 12 + 1:02d}"


def _mae(actual: np.ndarray, predicted: np.ndarray) -> float:
    return float(np.mean(np.abs(actual - predicted)))


def _rmse(actual: np.ndarray, predicted: np.ndarray) -> float:
    return float(np.sqrt(np.mean((actual - predicted) ** 2)))


def _mape(actual: np.ndarray, predicted: np.ndarray) -> float | None:
    valid = actual != 0
    if not np.any(valid):
        return None
    return float(np.mean(np.abs((actual[valid] - predicted[valid]) / actual[valid])) * 100)


def _linear_predictions(train_values: np.ndarray, indexes: np.ndarray, predict_indexes: np.ndarray) -> np.ndarray:
    model = LinearRegression()
    model.fit(indexes.reshape(-1, 1), train_values)
    return model.predict(predict_indexes.reshape(-1, 1))


def forecast_metric(metric: str, horizon: int = FORECAST_HORIZON) -> dict:
    if metric not in METRIC_QUERIES:
        raise ValueError(f"Desteklenmeyen tahmin metriği: {metric}")
    if not 1 <= horizon <= 12:
        raise ValueError("Tahmin ufku 1 ile 12 ay arasında olmalıdır.")

    rows = fetch_all(METRIC_QUERIES[metric])
    rows = [row for row in rows if row["month"] and isinstance(row["value"], (int, float))]
    if len(rows) < MINIMUM_MONTHS:
        raise ValueError(f"Tahmin için en az {MINIMUM_MONTHS} aylık veri gerekir.")

    rows = rows[-36:]
    months = [row["month"] for row in rows]
    values = np.asarray([float(row["value"]) for row in rows], dtype=float)
    test_size = min(3, max(1, len(values) // 5))
    split = len(values) - test_size
    train_values = values[:split]
    train_indexes = np.arange(split, dtype=float)
    test_indexes = np.arange(split, len(values), dtype=float)

    candidate_predictions = {
        "linear_regression": _linear_predictions(train_values, train_indexes, test_indexes),
        "moving_average_3": np.asarray([
            np.mean(train_values[max(0, index - 3):index]) for index in range(split, len(values))
        ]),
    }
    evaluations = []
    for model_name, predictions in candidate_predictions.items():
        evaluations.append({
            "model": model_name,
            "mae": round(_mae(values[split:], predictions), 2),
            "rmse": round(_rmse(values[split:], predictions), 2),
            "mape": round(_mape(values[split:], predictions), 2) if _mape(values[split:], predictions) is not None else None,
        })
    best_model = min(evaluations, key=lambda item: item["mae"])["model"]

    future_indexes = np.arange(len(values), len(values) + horizon, dtype=float)
    if best_model == "linear_regression":
        future_values = _linear_predictions(values, np.arange(len(values), dtype=float), future_indexes)
    else:
        history = list(values)
        forecast_values = []
        for _ in range(horizon):
            value = float(np.mean(history[-3:]))
            forecast_values.append(value)
            history.append(value)
        future_values = np.asarray(forecast_values)

    return {
        "metric": metric,
        "metric_label": {"transaction_volume": "Brüt işlem hacmi", "revenue_proxy": "Pozitif işlem tutarı (gelir proxy’si)", "expenses": "Doğrulanmış gider"}[metric],
        "model": best_model,
        "training_months": len(values),
        "evaluation_window_months": test_size,
        "evaluation": evaluations,
        "actuals": [{"month": month, "value": round(value, 2)} for month, value in zip(months, values)],
        "forecast": [
            {"month": _next_month(months[-1], index + 1), "value": round(max(float(value), 0), 2)}
            for index, value in enumerate(future_values)
        ],
        "caveat": "Tahmin tarihsel aylık toplamların basit modellerle uzatımıdır; bütçe veya finansal tavsiye değildir.",
    }


def get_forecasts(horizon: int = FORECAST_HORIZON) -> dict:
    return {
        metric: forecast_metric(metric, horizon=horizon)
        for metric in METRIC_QUERIES
    }


__all__ = ["forecast_metric", "get_forecasts"]
