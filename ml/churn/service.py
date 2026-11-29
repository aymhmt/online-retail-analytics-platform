from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
import json

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from api.services.warehouse import connect_warehouse, fetch_all

OBSERVATION_DAYS = 90
HISTORY_DAYS = 180
HIGH_RISK_THRESHOLD = 0.7
MEDIUM_RISK_THRESHOLD = 0.5
LOW_RISK_THRESHOLD = 0.2
ASSESSMENT_VERSION = 1
ASSESSMENT_TABLE = "churn_customer_assessments"
ASSESSMENT_METADATA_TABLE = "churn_assessment_metadata"
FEATURES = (
    "transactions_history",
    "transactions_recent_history",
    "gross_volume_history",
    "average_amount_history",
    "active_accounts",
    "total_balance_snapshot",
)


def _parse_date(value) -> date | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")[:19]).date()
    except ValueError:
        try:
            return date.fromisoformat(str(value)[:10])
        except ValueError:
            return None


def _build_training_cohort() -> tuple[list[dict], date]:
    customers = fetch_all(
        """
        SELECT m.musteri_id, COUNT(DISTINCT h.hesap_id) AS account_count,
               SUM(CASE WHEN h.durum = 'Aktif' THEN 1 ELSE 0 END) AS active_accounts,
               SUM(CASE WHEN typeof(h.bakiye) IN ('integer','real') THEN h.bakiye ELSE 0 END) AS total_balance
        FROM dim_musteri m
        LEFT JOIN dim_hesap h ON h.musteri_id = m.musteri_id
        GROUP BY m.musteri_id ORDER BY m.musteri_id
        """
    )
    transactions = fetch_all(
        """
        SELECT h.musteri_id, t.islem_tarihi, t.tutar
        FROM fact_islem t
        JOIN dim_hesap h ON h.hesap_id = t.hesap_id
        WHERE strftime('%Y-%m-%d', t.islem_tarihi) IS NOT NULL
        ORDER BY t.islem_tarihi
        """
    )
    activity: dict[int, list[tuple[date, float]]] = defaultdict(list)
    all_dates = []
    for row in transactions:
        transaction_date = _parse_date(row["islem_tarihi"])
        if transaction_date is None:
            continue
        amount = row["tutar"]
        amount_value = float(amount) if isinstance(amount, (int, float)) else 0.0
        activity[row["musteri_id"]].append((transaction_date, amount_value))
        all_dates.append(transaction_date)
    if len(all_dates) < 10:
        raise ValueError("Churn proxy eğitimi için yeterli tarihli işlem bulunamadı.")

    latest_date = max(all_dates)
    cutoff = latest_date - timedelta(days=OBSERVATION_DAYS)
    history_start = cutoff - timedelta(days=HISTORY_DAYS)
    cohort = []
    for customer in customers:
        customer_activity = activity.get(customer["musteri_id"], [])
        history = [(tx_date, amount) for tx_date, amount in customer_activity if history_start <= tx_date <= cutoff]
        outcome = [(tx_date, amount) for tx_date, amount in customer_activity if cutoff < tx_date <= latest_date]
        # This is an observed inactivity proxy, not a labeled customer-churn event.
        customer["inactive_proxy"] = int(not outcome)
        customer["transactions_history"] = len([item for item in customer_activity if item[0] <= cutoff])
        customer["transactions_recent_history"] = len(history)
        customer["gross_volume_history"] = sum(abs(amount) for _, amount in history)
        customer["average_amount_history"] = (
            sum(abs(amount) for _, amount in history) / len(history) if history else 0.0
        )
        customer["active_accounts"] = int(customer["active_accounts"] or 0)
        customer["total_balance_snapshot"] = float(customer["total_balance"] or 0)
        customer["last_observed_transaction"] = max(
            (tx_date for tx_date, _ in customer_activity),
            default=None,
        )
        cohort.append(customer)
    return cohort, latest_date


def _risk_reasons(customer: dict, median_balance: float) -> list[str]:
    reasons = []
    if customer["transactions_recent_history"] == 0:
        reasons.append("Önceki 90 günlük pencerede işlem yok")
    elif customer["transactions_recent_history"] <= 2:
        reasons.append("Önceki dönemde işlem sıklığı düşük")
    if customer["transactions_history"] < 3:
        reasons.append("Toplam işlem geçmişi sınırlı")
    if customer["active_accounts"] == 0:
        reasons.append("Aktif hesap bulunmuyor")
    if customer["total_balance_snapshot"] < median_balance:
        reasons.append("Bakiye müşteri medyanının altında")
    return reasons[:3] or ["Belirgin olumsuz aktivite göstergesi saptanmadı"]


def _risk_level(score: float) -> str:
    if score > HIGH_RISK_THRESHOLD:
        return "High"
    if score >= MEDIUM_RISK_THRESHOLD:
        return "Medium"
    return "Low"


def _load_assessment_snapshot() -> tuple[list[dict], dict] | None:
    with connect_warehouse(write=True) as connection:
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {ASSESSMENT_TABLE} (
                customer_id TEXT PRIMARY KEY,
                assessment_version INTEGER NOT NULL,
                payload TEXT NOT NULL
            )
            """
        )
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {ASSESSMENT_METADATA_TABLE} (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                assessment_version INTEGER NOT NULL,
                payload TEXT NOT NULL
            )
            """
        )
        metadata_row = connection.execute(
            f"""
            SELECT payload FROM {ASSESSMENT_METADATA_TABLE}
            WHERE id = 1 AND assessment_version = ?
            """,
            (ASSESSMENT_VERSION,),
        ).fetchone()
        if metadata_row is None:
            return None

        customer_rows = connection.execute(
            f"""
            SELECT payload FROM {ASSESSMENT_TABLE}
            WHERE assessment_version = ?
            """,
            (ASSESSMENT_VERSION,),
        ).fetchall()
    return (
        [json.loads(row[0]) for row in customer_rows],
        json.loads(metadata_row[0]),
    )


def _save_assessment_snapshot(customers: list[dict], metadata: dict) -> None:
    with connect_warehouse(write=True) as connection:
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {ASSESSMENT_TABLE} (
                customer_id TEXT PRIMARY KEY,
                assessment_version INTEGER NOT NULL,
                payload TEXT NOT NULL
            )
            """
        )
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {ASSESSMENT_METADATA_TABLE} (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                assessment_version INTEGER NOT NULL,
                payload TEXT NOT NULL
            )
            """
        )
        current_customer_ids = {
            str(row[0])
            for row in connection.execute("SELECT musteri_id FROM dim_musteri").fetchall()
        }
        snapshot_customers = [
            customer for customer in customers
            if str(customer["customer_id"]) in current_customer_ids
        ]
        connection.execute(f"DELETE FROM {ASSESSMENT_TABLE}")
        connection.executemany(
            f"""
            INSERT INTO {ASSESSMENT_TABLE} (customer_id, assessment_version, payload)
            VALUES (?, ?, ?)
            """,
            [
                (
                    str(customer["customer_id"]),
                    ASSESSMENT_VERSION,
                    json.dumps(customer, ensure_ascii=False),
                )
                for customer in snapshot_customers
            ],
        )
        connection.execute(
            f"""
            INSERT INTO {ASSESSMENT_METADATA_TABLE} (id, assessment_version, payload)
            VALUES (1, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                assessment_version = excluded.assessment_version,
                payload = excluded.payload
            """,
            (ASSESSMENT_VERSION, json.dumps(metadata, ensure_ascii=False)),
        )


def _build_response(customers: list[dict], metadata: dict, limit: int) -> dict:
    result = dict(metadata)
    result["training_customers"] = len(customers)
    result["proxy_class_counts"] = {
        "active_proxy": sum(not customer["inactivity_proxy_label"] for customer in customers),
        "inactive_proxy": sum(customer["inactivity_proxy_label"] for customer in customers),
    }
    result["risk_level_counts"] = {
        level: sum(customer["risk_level"] == level for customer in customers)
        for level in ("High", "Medium", "Low")
    }
    result["customers"] = [
        customer for customer in customers
        if customer["risk_level"] == "High"
    ][:limit]
    return result


def score_churn_risk(limit: int = 100) -> dict:
    snapshot = _load_assessment_snapshot()
    if snapshot is not None:
        customers, metadata = snapshot
        return _build_response(customers, metadata, limit)

    cohort, latest_date = _build_training_cohort()
    labels = np.array([row["inactive_proxy"] for row in cohort], dtype=int)
    class_counts = np.bincount(labels, minlength=2)
    enough_classes = int(class_counts.min()) >= 2
    matrix = np.array([[float(row[name]) for name in FEATURES] for row in cohort], dtype=float)
    probabilities = np.array(labels, dtype=float)
    metrics = None
    model_name = "rule_based_inactivity_proxy"

    if enough_classes and len(cohort) >= 20:
        train_x, test_x, train_y, test_y = train_test_split(
            matrix,
            labels,
            test_size=0.25,
            random_state=42,
            stratify=labels,
        )
        model = make_pipeline(
            StandardScaler(),
            LogisticRegression(class_weight="balanced", max_iter=1000, random_state=42),
            memory=None,
        )
        model.fit(train_x, train_y)
        probabilities = model.predict_proba(matrix)[:, 1]
        test_probabilities = model.predict_proba(test_x)[:, 1]
        predictions = (test_probabilities >= 0.5).astype(int)
        metrics = {
            "accuracy": round(float(accuracy_score(test_y, predictions)), 4),
            "precision": round(float(precision_score(test_y, predictions, zero_division=0)), 4),
            "recall": round(float(recall_score(test_y, predictions, zero_division=0)), 4),
            "f1": round(float(f1_score(test_y, predictions, zero_division=0)), 4),
            "roc_auc": round(float(roc_auc_score(test_y, test_probabilities)), 4),
            "test_size": len(test_y),
        }
        model_name = "LogisticRegression"
        classifier = model.named_steps["logisticregression"]
        feature_impact = [
            {"feature": feature, "direction": "risk_increases" if coefficient > 0 else "risk_decreases", "weight": round(float(abs(coefficient)), 4)}
            for feature, coefficient in zip(FEATURES, classifier.coef_[0])
        ]
        feature_impact.sort(key=lambda item: item["weight"], reverse=True)
    else:
        model = None
        feature_impact = []

    median_balance = float(np.median([row["total_balance_snapshot"] for row in cohort])) if cohort else 0.0
    customers = []
    for row, probability in zip(cohort, probabilities):
        score = float(probability)
        risk = _risk_level(score)
        recommended_action = {
            "High": "Durdur / İncele",
            "Medium": "İnceleme Gerekli",
            "Low": "Takip Et",
        }.get(risk, "Takip Et")
        customers.append(
            {
                "customer_id": row["musteri_id"],
                "risk_score": round(score, 4),
                "risk_level": risk,
                "recommended_action": recommended_action,
                "inactivity_proxy_label": bool(row["inactive_proxy"]),
                "last_transaction": row["last_observed_transaction"].isoformat() if row["last_observed_transaction"] else None,
                "transactions_recent_history": row["transactions_recent_history"],
                "risk_factors": _risk_reasons(row, median_balance),
            }
        )
    customers.sort(key=lambda item: item["risk_score"], reverse=True)
    metadata = {
        "model": model_name,
        "risk_thresholds": {
            "high": HIGH_RISK_THRESHOLD,
            "medium": MEDIUM_RISK_THRESHOLD,
            "low": LOW_RISK_THRESHOLD,
        },
        "label_definition": f"En güncel işlem tarihinden önceki {OBSERVATION_DAYS} günde işlem olmaması; churn etiketi değildir.",
        "observation_cutoff": (latest_date - timedelta(days=OBSERVATION_DAYS)).isoformat(),
        "evaluation": metrics,
        "feature_impact": feature_impact,
        "top_reasons": list(FEATURES),
        "caveat": "Sonuçlar veri içi inaktivite proxy’sine dayanır; gerçek churn etiketiyle doğrulanmış müşteri kaybı tahmini değildir.",
    }
    _save_assessment_snapshot(customers, metadata)
    return _build_response(customers, metadata, limit)


__all__ = ["score_churn_risk"]
