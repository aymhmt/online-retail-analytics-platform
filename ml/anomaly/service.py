from collections import Counter
from datetime import datetime
import json

import numpy as np

from api.services.warehouse import connect_warehouse, fetch_all

MINIMUM_SAMPLE_SIZE = 20
CONTAMINATION = 0.05
ASSESSMENT_VERSION = 1
ASSESSMENT_TABLE = "transaction_anomaly_assessments"


def _load_numeric_transactions() -> list[dict]:
    rows = fetch_all(
        """
        SELECT
            t.islem_id,
            t.hesap_id,
            t.islem_tarihi,
            t.tutar,
            t.islem_turu,
            t.kanal
        FROM fact_islem t
        WHERE t.tutar IS NOT NULL
        ORDER BY t.islem_tarihi DESC
        """
    )
    account_rows = fetch_all(
        "SELECT hesap_id, musteri_id, hesap_turu, durum FROM dim_hesap"
    )
    customer_rows = fetch_all(
        "SELECT musteri_id, ad_soyad AS customer_name, segment AS customer_segment FROM dim_musteri"
    )
    return _enrich_transaction_rows(rows, account_rows, customer_rows)


def _enrich_transaction_rows(rows: list[dict], account_rows: list[dict], customer_rows: list[dict]) -> list[dict]:
    account_by_id = _unique_accounts(account_rows)
    customer_by_id = {
        row["musteri_id"]: row
        for row in customer_rows
        if row.get("musteri_id") is not None
    }
    enriched_rows = []
    for row in rows:
        enriched = _enrich_transaction_row(row, account_by_id, customer_by_id)
        if enriched is not None:
            enriched_rows.append(enriched)
    return enriched_rows


def _unique_accounts(account_rows: list[dict]) -> dict:
    account_counts = Counter(row["hesap_id"] for row in account_rows if row.get("hesap_id") is not None)
    return {
        row["hesap_id"]: row
        for row in account_rows
        if row.get("hesap_id") is not None and account_counts[row["hesap_id"]] == 1
    }


def _enrich_transaction_row(row: dict, account_by_id: dict, customer_by_id: dict) -> dict | None:
    if not isinstance(row.get("tutar"), (int, float)):
        return None
    account = account_by_id.get(row.get("hesap_id"))
    customer_id = account.get("musteri_id") if account is not None else None
    customer = customer_by_id.get(customer_id) if customer_id is not None else None
    row["customer_id"] = customer_id
    row["customer_name"] = customer.get("customer_name") if customer else None
    row["customer_segment"] = customer.get("customer_segment") if customer else None
    row["account_type"] = account.get("hesap_turu") if account else None
    row["account_status"] = account.get("durum") if account else None
    return row



def _parse_transaction_dates(transactions: list[dict]) -> tuple[list[datetime | None], Counter]:
    parsed_dates = []
    account_day_counts: Counter = Counter()
    for row in transactions:
        try:
            parsed = datetime.fromisoformat(str(row["islem_tarihi"]).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            parsed = None
        parsed_dates.append(parsed)
        if parsed is not None:
            account_day_counts[(row["hesap_id"], parsed.date())] += 1
    return parsed_dates, account_day_counts


def _rule_reasons(row: dict, parsed_date: datetime | None, absolute_amount: float, amount_threshold: float, frequency_counts: Counter, frequency_threshold: int) -> list[str]:
    reasons = []
    if absolute_amount >= amount_threshold:
        reasons.append("Tutar işlem dağılımının üst %1 diliminde")
    if parsed_date is None:
        return reasons
    daily_count = frequency_counts[(row["hesap_id"], parsed_date.date())]
    if daily_count >= frequency_threshold:
        reasons.append(f"Hesap için aynı gün işlem sıklığı yüksek ({daily_count})")
    if parsed_date.hour != 0 and (parsed_date.hour < 6 or parsed_date.hour >= 23):
        reasons.append("İşlem saati olağan dışı zaman aralığında")
    return reasons


def _risk_level(score: float) -> str:
    if score >= 0.7:
        return "high"
    if score >= 0.4:
        return "medium"
    return "low"


def _unique_transactions(transactions: list[dict]) -> list[dict]:
    unique_rows = {}
    for row in transactions:
        transaction_id = row.get("islem_id")
        if transaction_id is not None:
            unique_rows.setdefault(str(transaction_id), row)
    return list(unique_rows.values())


def _build_anomaly_result(row: dict, label: int, decision_score: float, score_bounds: tuple[float, float],
                          amount: float, amount_threshold: float, parsed_date: datetime | None,
                          frequency_counts: Counter, frequency_threshold: int) -> dict | None:
    reasons = _rule_reasons(row, parsed_date, amount, amount_threshold, frequency_counts, frequency_threshold)
    minimum_score, maximum_score = score_bounds
    ml_score = (maximum_score - decision_score) / (maximum_score - minimum_score) if maximum_score > minimum_score else 0.0
    if label != -1 and not reasons:
        return None
    if label == -1:
        reasons.insert(0, "Isolation Forest davranış sapması")
    risk_score = 0.65 * ml_score + 0.35 * min(len(reasons) / 3, 1.0)
    risk_level = _risk_level(risk_score)
    recommended_action = {
        "high": "Durdur / İncele",
        "medium": "İnceleme Gerekli",
        "low": "Takip Et",
    }.get(risk_level, "Takip Et")
    customer_id = row.get("customer_id")
    customer_name = row.get("customer_name") or (f"Müşteri #{customer_id}" if customer_id is not None else "Müşteri bilinmiyor")
    return {
        "transaction_id": row["islem_id"],
        "account_id": row["hesap_id"],
        "customer_id": customer_id,
        "customer_name": customer_name,
        "customer_segment": row.get("customer_segment"),
        "account_type": row.get("account_type"),
        "account_status": row.get("account_status"),
        "date": row["islem_tarihi"],
        "amount": float(row["tutar"]),
        "transaction_type": row["islem_turu"],
        "channel": row["kanal"],
        "anomaly_score": round(ml_score, 5),
        "risk_score": round(risk_score, 5),
        "risk_level": risk_level,
        "recommended_action": recommended_action,
        "anomaly_reasons": reasons,
        "review_status": "inceleme_adayi",
    }


def _load_assessment_snapshot() -> dict[str, dict | None]:
    with connect_warehouse(write=True) as connection:
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {ASSESSMENT_TABLE} (
                transaction_id TEXT PRIMARY KEY,
                assessment_version INTEGER NOT NULL,
                is_anomaly INTEGER NOT NULL,
                payload TEXT
            )
            """
        )
        rows = connection.execute(
            f"""
            SELECT transaction_id, payload
            FROM {ASSESSMENT_TABLE}
            WHERE assessment_version = ?
            """,
            (ASSESSMENT_VERSION,),
        ).fetchall()
    return {
        str(row[0]): json.loads(row[1]) if row[1] is not None else None
        for row in rows
    }


def _save_assessments(assessments: dict[str, dict | None]) -> None:
    if not assessments:
        return
    with connect_warehouse(write=True) as connection:
        connection.executemany(
            f"""
            INSERT INTO {ASSESSMENT_TABLE}
                (transaction_id, assessment_version, is_anomaly, payload)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(transaction_id) DO UPDATE SET
                assessment_version = excluded.assessment_version,
                is_anomaly = excluded.is_anomaly,
                payload = excluded.payload
            WHERE {ASSESSMENT_TABLE}.assessment_version != excluded.assessment_version
            """,
            [
                (
                    transaction_id,
                    ASSESSMENT_VERSION,
                    int(result is not None),
                    json.dumps(result, ensure_ascii=False) if result is not None else None,
                )
                for transaction_id, result in assessments.items()
            ],
        )


def _score_transactions(transactions: list[dict]) -> dict[str, dict | None]:
    from sklearn.ensemble import IsolationForest

    if len(transactions) < MINIMUM_SAMPLE_SIZE:
        raise ValueError(
            f"Anomali taraması için en az {MINIMUM_SAMPLE_SIZE} işlem gerekir."
        )

    values = [[float(row["tutar"])] for row in transactions]
    model = IsolationForest(
        n_estimators=200,
        contamination=CONTAMINATION,
        random_state=42,
    )
    labels = model.fit_predict(values)
    decision_scores = model.decision_function(values)
    absolute_amounts = np.abs(np.asarray([float(row["tutar"]) for row in transactions]))
    high_amount_threshold = float(np.quantile(absolute_amounts, 0.99))
    parsed_dates, account_day_counts = _parse_transaction_dates(transactions)
    daily_frequency_threshold = max(
        5,
        int(np.quantile(list(account_day_counts.values()), 0.95)) if account_day_counts else 5,
    )
    assessments = {}
    score_bounds = (float(np.min(decision_scores)), float(np.max(decision_scores)))
    for row, label, decision_score, absolute_amount, parsed_date in zip(
        transactions, labels, decision_scores, absolute_amounts, parsed_dates
    ):
        result = _build_anomaly_result(
            row, int(label), float(decision_score), score_bounds, float(absolute_amount),
            high_amount_threshold, parsed_date, account_day_counts, daily_frequency_threshold,
        )
        assessments[str(row["islem_id"])] = result

    return assessments


def detect_transaction_anomalies(limit: int = 10) -> dict:
    transactions = _unique_transactions(_load_numeric_transactions())
    if len(transactions) < MINIMUM_SAMPLE_SIZE:
        raise ValueError(
            f"Anomali taraması için en az {MINIMUM_SAMPLE_SIZE} işlem gerekir."
        )

    assessments = _load_assessment_snapshot()
    missing_assessments = [
        row for row in transactions
        if str(row["islem_id"]) not in assessments
    ]
    if missing_assessments:
        scored = _score_transactions(transactions)
        new_assessments = {
            str(row["islem_id"]): scored[str(row["islem_id"])]
            for row in missing_assessments
        }
        _save_assessments(new_assessments)
        assessments.update(new_assessments)

    current_ids = {str(row["islem_id"]) for row in transactions}
    anomalies = [
        result for transaction_id, result in assessments.items()
        if transaction_id in current_ids and result is not None
    ]
    anomalies.sort(key=lambda item: item["risk_score"], reverse=True)
    
    return {
        "model": "IsolationForest",
        "combined_method": "IsolationForest + tutar/sıklık/saat kuralları",
        "sample_size": len(transactions),
        "contamination": CONTAMINATION,
        "anomaly_count": len(anomalies),
        "risk_level_counts": {
            level: sum(item["risk_level"] == level for item in anomalies)
            for level in ("high", "medium", "low")
        },
        "assessment_version": ASSESSMENT_VERSION,
        "results": anomalies[:limit],
    }