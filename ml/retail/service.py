from __future__ import annotations

from datetime import date
from functools import lru_cache
import math

import numpy as np
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from api.services.retail_analytics import get_all_customer_features
from api.services import warehouse
from api.services.warehouse import fetch_all

INACTIVITY_THRESHOLD_DAYS = 90
INACTIVITY_SCORE_CAP_DAYS = 180
MINIMUM_ORDER_HISTORY = 2
ANOMALY_SAMPLE_LIMIT = 25_000
MINIMUM_ANOMALY_SAMPLE = 20
ANOMALY_REVIEW_RATE = 0.02
FORECAST_MINIMUM_MONTHS = 6


def _warehouse_revision() -> tuple[str, int, int, int, int]:
    path = warehouse.WAREHOUSE_PATH
    stat = path.stat()
    return (
        str(path.resolve()),
        stat.st_dev,
        stat.st_ino,
        stat.st_size,
        stat.st_mtime_ns,
    )


def score_customer_inactivity(limit: int = 200) -> dict:
    if not 1 <= limit <= 5000:
        raise ValueError("limit 1 ile 5000 arasında olmalıdır.")
    customers = get_all_customer_features()
    if not customers:
        raise ValueError("İnaktivite analizi için müşteri verisi bulunamadı.")
    as_of_date = customers[0]["as_of_date"]
    assessed = []
    insufficient = 0
    for customer in customers:
        order_count = int(customer["order_count"] or 0)
        recency = customer["recency_days"]
        if order_count < MINIMUM_ORDER_HISTORY or recency is None:
            insufficient += 1
            continue
        score = min(max(float(recency) / INACTIVITY_SCORE_CAP_DAYS, 0.0), 1.0)
        status = (
            "high"
            if recency >= INACTIVITY_THRESHOLD_DAYS
            else "watch"
            if recency >= INACTIVITY_THRESHOLD_DAYS // 2
            else "recent"
        )
        assessed.append(
            {
                "customer_id": customer["customer_id"],
                "country": customer["country"],
                "order_count": order_count,
                "net_sales_gbp": customer["net_sales_gbp"],
                "last_purchase_date": customer["last_purchase_date"],
                "recency_days": int(recency),
                "priority_score": round(score, 4),
                "activity_status": status,
            }
        )
    assessed.sort(
        key=lambda item: (-item["priority_score"], -item["net_sales_gbp"], item["customer_id"])
    )
    return {
        "method": "Historical purchase recency heuristic",
        "as_of_date": as_of_date,
        "inactivity_threshold_days": INACTIVITY_THRESHOLD_DAYS,
        "assessed_customers": len(assessed),
        "insufficient_history_customers": insufficient,
        "high_priority_count": sum(
            customer["activity_status"] == "high" for customer in assessed
        ),
        "caveat": (
            "Bu, 2011-12-09 tarihli gözlem penceresindeki son alışverişe dayalı "
            "inaktivite öncelik sinyalidir; churn etiketi, churn olasılığı veya "
            "güncel müşteri durumu değildir."
        ),
        "customers": assessed[:limit],
    }


def segment_customers(clusters: int | None = None) -> dict:
    if clusters is not None and not 2 <= clusters <= 6:
        raise ValueError("clusters 2 ile 6 arasında olmalıdır.")
    return _segment_customers_cached(_warehouse_revision(), clusters)


@lru_cache(maxsize=4)
def _segment_customers_cached(
    revision: tuple[str, int, int, int, int],
    clusters: int | None,
) -> dict:
    customers = get_all_customer_features()
    if len(customers) < 4:
        raise ValueError("RFM segmentasyonu için en az 4 müşteri gerekir.")
    matrix = np.asarray(
        [
            [
                np.log1p(max(float(row["recency_days"] or 0), 0)),
                np.log1p(max(float(row["order_count"] or 0), 0)),
                math.copysign(
                    math.log1p(abs(float(row["net_sales_gbp"] or 0))),
                    float(row["net_sales_gbp"] or 0),
                ),
            ]
            for row in customers
        ],
        dtype=float,
    )
    scaled = StandardScaler().fit_transform(matrix)
    unique_profiles = len(np.unique(scaled, axis=0))
    if unique_profiles < 2:
        raise ValueError("RFM segmentasyonu için en az iki farklı profil gerekir.")

    silhouette = None
    model = None
    if clusters is None:
        candidates = []
        for count in range(2, min(6, len(customers) - 1, unique_profiles) + 1):
            model = KMeans(n_clusters=count, random_state=42, n_init=20)
            labels = model.fit_predict(scaled)
            if 1 < len(np.unique(labels)) < len(customers):
                candidates.append((silhouette_score(scaled, labels), count, model, labels))
        if not candidates:
            raise ValueError("RFM segmentasyonu için geçerli küme yapısı bulunamadı.")
        silhouette, cluster_count, model, labels = max(
            candidates, key=lambda result: (result[0], -result[1])
        )
        selection_method = "silhouette"
    else:
        cluster_count = min(clusters, len(customers), unique_profiles)
        model = KMeans(n_clusters=cluster_count, random_state=42, n_init=20)
        labels = model.fit_predict(scaled)
        if 1 < len(np.unique(labels)) < len(customers):
            silhouette = float(silhouette_score(scaled, labels))
        selection_method = "requested"

    output = []
    summaries = {}
    recency_values = [float(row["recency_days"] or 0) for row in customers]
    order_values = [float(row["order_count"] or 0) for row in customers]
    sales_values = [float(row["net_sales_gbp"] or 0) for row in customers]
    recency_median = float(np.median(recency_values))
    order_median = float(np.median(order_values))
    sales_median = float(np.median(sales_values))
    for row, label in zip(customers, labels):
        name = f"Cluster {int(label) + 1}"
        summary = summaries.setdefault(
            name,
            {
                "customer_count": 0,
                "net_sales_gbp": 0.0,
                "order_count": 0,
                "recency_days_total": 0.0,
            },
        )
        summary["customer_count"] += 1
        summary["net_sales_gbp"] += float(row["net_sales_gbp"] or 0)
        summary["order_count"] += int(row["order_count"] or 0)
        summary["recency_days_total"] += float(row["recency_days"] or 0)
        output.append(
            {
                "customer_id": row["customer_id"],
                "country": row["country"],
                "segment": name,
                "recency_days": row["recency_days"],
                "order_count": int(row["order_count"] or 0),
                "net_sales_gbp": float(row["net_sales_gbp"] or 0),
            }
        )
    for summary in summaries.values():
        summary["net_sales_gbp"] = round(summary["net_sales_gbp"], 2)
        customer_count = summary["customer_count"]
        average_recency = summary.pop("recency_days_total") / customer_count
        average_orders = summary["order_count"] / customer_count
        average_sales = summary["net_sales_gbp"] / customer_count
        if average_recency <= recency_median:
            label = (
                "Yakın dönemde değerli"
                if average_orders >= order_median or average_sales >= sales_median
                else "Yakın dönemde gelişen"
            )
        else:
            label = (
                "Tarihsel değeri yüksek · recency yüksek"
                if average_orders >= order_median or average_sales >= sales_median
                else "Tarihsel etkileşimi düşük"
            )
        summary["label"] = label
        summary["average_recency_days"] = round(average_recency, 1)
        summary["average_orders"] = round(average_orders, 2)
        summary["average_net_sales_gbp"] = round(average_sales, 2)
    for customer, label in zip(output, labels):
        customer["segment_label"] = summaries[f"Cluster {int(label) + 1}"]["label"]
    output.sort(key=lambda row: (row["segment"], -row["net_sales_gbp"]))
    return {
        "method": "KMeans on scaled log-RFM features",
        "cluster_selection": selection_method,
        "cluster_count": cluster_count,
        "silhouette_score": round(float(silhouette), 4) if silhouette is not None else None,
        "feature_names": ["recency_days", "order_count", "net_sales_gbp"],
        "customer_count": len(output),
        "as_of_date": customers[0]["as_of_date"],
        "segments": summaries,
        "customers": output,
        "caveat": "Keşifsel müşteri gruplarıdır; finansal veya churn etiketi değildir.",
    }


def detect_sales_outliers(limit: int = 50) -> dict:
    if not 1 <= limit <= 500:
        raise ValueError("limit 1 ile 500 arasında olmalıdır.")
    report = _detect_sales_outliers_cached(_warehouse_revision())
    return {**report, "results": report["results"][:limit]}


@lru_cache(maxsize=1)
def _detect_sales_outliers_cached(
    revision: tuple[str, int, int, int, int],
) -> dict:
    total_rows = fetch_all(
        """
        SELECT COUNT(*) AS row_count
        FROM fact_sales_line s
        JOIN dim_invoice i USING (invoice_no)
        WHERE i.is_cancellation = 0
        """
    )[0]["row_count"]
    stride = max(1, math.ceil(total_rows / ANOMALY_SAMPLE_LIMIT))
    rows = fetch_all(
        """
        SELECT s.line_id, s.invoice_no, i.invoice_date, i.customer_id,
               s.product_id, p.description, s.quantity, s.unit_price_gbp,
               s.line_total_gbp
        FROM fact_sales_line s
        JOIN dim_invoice i USING (invoice_no)
        JOIN dim_product p USING (product_id)
        WHERE i.is_cancellation = 0 AND s.line_id % ? = 0
        ORDER BY s.line_id
        LIMIT ?
        """,
        (stride, ANOMALY_SAMPLE_LIMIT),
    )
    if len(rows) < MINIMUM_ANOMALY_SAMPLE:
        raise ValueError(
            f"Satış satırı sapma analizi için en az {MINIMUM_ANOMALY_SAMPLE} kayıt gerekir."
        )

    values = np.asarray(
        [
            [
                math.copysign(math.log1p(abs(float(row[key]))), float(row[key]))
                for key in ("quantity", "unit_price_gbp", "line_total_gbp")
            ]
            for row in rows
        ],
        dtype=float,
    )
    if not np.isfinite(values).all():
        raise ValueError("Satış verisinde sonlu olmayan özellik bulundu.")
    model = IsolationForest(
        n_estimators=150,
        contamination=ANOMALY_REVIEW_RATE,
        random_state=42,
        n_jobs=1,
    )
    labels = model.fit_predict(values)
    scores = -model.decision_function(values)
    lower, upper = float(scores.min()), float(scores.max())
    scored = []
    for row, label, score in zip(rows, labels, scores):
        if label != -1:
            continue
        normalized = (float(score) - lower) / (upper - lower) if upper > lower else 0.0
        reasons = []
        if abs(float(row["quantity"])) >= 100:
            reasons.append("Satır miktarı yüksek")
        if abs(float(row["unit_price_gbp"])) >= 100:
            reasons.append("Birim fiyatı yüksek")
        if not reasons:
            reasons.append("Satış satırı çok değişkenli örüntüden ayrışıyor")
        scored.append(
            {
                "line_id": row["line_id"],
                "invoice_no": row["invoice_no"],
                "invoice_date": row["invoice_date"],
                "customer_id": row["customer_id"],
                "product_id": row["product_id"],
                "description": row["description"],
                "quantity": row["quantity"],
                "unit_price_gbp": row["unit_price_gbp"],
                "line_total_gbp": row["line_total_gbp"],
                "review_priority": round(normalized, 4),
                "reasons": reasons,
            }
        )
    scored.sort(key=lambda item: (-item["review_priority"], item["line_id"]))
    return {
        "method": "Isolation Forest on signed-log sales-line features",
        "sample_size": len(rows),
        "sample_scope": "Tüm gözlem dönemine yayılan deterministik örnek",
        "review_rate": ANOMALY_REVIEW_RATE,
        "outlier_count": len(scored),
        "results": scored[:500],
        "caveat": (
            "Model dönem geneline yayılan en fazla 25.000 satış satırında eğitilir; "
            "%2 eşiği inceleme kuyruğu içindir, olasılık veya hata kararı değildir."
        ),
    }


METRIC_QUERIES = {
    "net_sales_gbp": """
        SELECT strftime('%Y-%m', i.invoice_date) AS month,
               SUM(s.line_total_gbp) AS value
        FROM fact_sales_line s JOIN dim_invoice i USING (invoice_no)
        WHERE i.is_cancellation = 0
        GROUP BY month ORDER BY month
    """,
    "order_count": """
        SELECT strftime('%Y-%m', invoice_date) AS month,
               COUNT(*) AS value
        FROM dim_invoice
        WHERE is_cancellation = 0
        GROUP BY month ORDER BY month
    """,
    "units_sold": """
        SELECT strftime('%Y-%m', i.invoice_date) AS month,
               SUM(CASE WHEN s.quantity > 0 THEN s.quantity ELSE 0 END) AS value
        FROM fact_sales_line s JOIN dim_invoice i USING (invoice_no)
        WHERE i.is_cancellation = 0
        GROUP BY month ORDER BY month
    """,
}


def _next_month(month: str, offset: int) -> str:
    year, month_number = (int(part) for part in month.split("-"))
    absolute_month = year * 12 + month_number - 1 + offset
    return f"{absolute_month // 12:04d}-{absolute_month % 12 + 1:02d}"


def _monthly_values(rows: list[dict]) -> tuple[list[str], np.ndarray]:
    monthly = {
        row["month"]: float(row["value"])
        for row in rows
        if row.get("month") and isinstance(row.get("value"), (int, float))
        and np.isfinite(float(row["value"]))
    }
    if not monthly:
        return [], np.asarray([], dtype=float)
    months = [min(monthly)]
    while months[-1] < max(monthly):
        months.append(_next_month(months[-1], 1))
    values = np.asarray([monthly.get(month, 0.0) for month in months], dtype=float)
    return months, values


def _predict(name: str, values: np.ndarray, horizon: int) -> np.ndarray:
    if name == "last_value":
        return np.full(horizon, float(values[-1]))
    if name == "moving_average_3":
        history = list(values)
        predictions = []
        for _ in range(horizon):
            estimate = float(np.mean(history[-3:]))
            predictions.append(estimate)
            history.append(estimate)
        return np.asarray(predictions)
    if name == "linear_trend":
        from sklearn.linear_model import LinearRegression

        positions = np.arange(len(values), dtype=float).reshape(-1, 1)
        model = LinearRegression().fit(positions, values)
        future = np.arange(len(values), len(values) + horizon, dtype=float).reshape(-1, 1)
        return model.predict(future)
    raise ValueError(f"Desteklenmeyen tahmin modeli: {name}")


def _backtest(values: np.ndarray) -> tuple[list[dict], int]:
    horizon = min(3, max(1, len(values) // 5))
    names = ("last_value", "moving_average_3", "linear_trend")
    first_origin = max(4, len(values) - 12 - horizon + 1)
    errors = {name: [] for name in names}
    for origin in range(first_origin, len(values) - horizon + 1):
        actual = values[origin:origin + horizon]
        for name in names:
            predicted = _predict(name, values[:origin], horizon)
            errors[name].extend(zip(actual, predicted))
    reports = []
    for name, pairs in errors.items():
        if not pairs:
            continue
        actual = np.asarray([pair[0] for pair in pairs], dtype=float)
        predicted = np.asarray([pair[1] for pair in pairs], dtype=float)
        reports.append(
            {
                "model": name,
                "mae": round(float(np.mean(np.abs(actual - predicted))), 2),
                "rmse": round(float(np.sqrt(np.mean((actual - predicted) ** 2))), 2),
                "backtest_points": len(actual),
            }
        )
    if not reports:
        raise ValueError("Tahmin modeli seçimi için yeterli backtest noktası yok.")
    return reports, horizon


def forecast_sales(metric: str = "net_sales_gbp", horizon: int = 3) -> dict:
    if metric not in METRIC_QUERIES:
        raise ValueError(f"Desteklenmeyen tahmin metriği: {metric}")
    if not 1 <= horizon <= 12:
        raise ValueError("Tahmin ufku 1 ile 12 ay arasında olmalıdır.")
    return _forecast_sales_cached(_warehouse_revision(), metric, horizon)


@lru_cache(maxsize=12)
def _forecast_sales_cached(
    revision: tuple[str, int, int, int, int],
    metric: str,
    horizon: int,
) -> dict:
    rows = fetch_all(METRIC_QUERIES[metric])
    months, values = _monthly_values(rows)
    if len(months) >= 1:
        next_month = date.fromisoformat(f"{_next_month(months[-1], 1)}-01")
        last_day = (next_month - date.resolution).day
        latest_observed = fetch_all(
            "SELECT MAX(date(invoice_date)) AS last_date FROM dim_invoice"
        )[0]["last_date"]
        if latest_observed and latest_observed < f"{months[-1]}-{last_day:02d}":
            months = months[:-1]
            values = values[:-1]
    if len(values) < FORECAST_MINIMUM_MONTHS:
        raise ValueError(f"Tahmin için en az {FORECAST_MINIMUM_MONTHS} tamamlanmış ay gerekir.")

    months, values = months[-36:], values[-36:]
    evaluations, evaluation_horizon = _backtest(values)
    best_model = min(evaluations, key=lambda item: (item["mae"], item["model"]))["model"]
    future = _predict(best_model, values, horizon)
    labels = {
        "net_sales_gbp": "Net satış (GBP)",
        "order_count": "Sipariş sayısı",
        "units_sold": "Satılan adet",
    }
    return {
        "metric": metric,
        "metric_label": labels[metric],
        "currency": "GBP" if metric == "net_sales_gbp" else None,
        "model": best_model,
        "training_months": len(values),
        "evaluation_window_months": evaluation_horizon,
        "backtest_method": "expanding_window",
        "evaluation": evaluations,
        "actuals": [
            {"month": month, "value": round(float(value), 2)}
            for month, value in zip(months, values)
        ],
        "forecast": [
            {
                "month": _next_month(months[-1], index + 1),
                "value": round(float(value), 2),
            }
            for index, value in enumerate(future)
        ],
        "caveat": (
            "Model, genişleyen pencere backtestinde MAE ile seçilen baz modeller "
            "arasından alınır. En son tamamlanmamış ay eğitimden çıkarılır; tahmin "
            "aralığı sunulmaz ve sonuçlar eski perakende veri dönemine aittir."
        ),
    }
