from __future__ import annotations

import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from api.services.warehouse import fetch_all

FEATURE_NAMES = ("transaction_count", "gross_volume", "total_balance", "active_accounts")


def _customer_features() -> list[dict]:
    return fetch_all(
        """
        WITH transaction_summary AS (
            SELECT h.musteri_id,
                   COUNT(t.islem_id) AS transaction_count,
                   SUM(CASE WHEN typeof(t.tutar) IN ('integer','real') THEN ABS(t.tutar) ELSE 0 END) AS gross_volume,
                   MAX(CASE WHEN strftime('%Y-%m-%d', t.islem_tarihi) IS NOT NULL THEN t.islem_tarihi END) AS last_transaction
            FROM dim_hesap h
            LEFT JOIN fact_islem t ON t.hesap_id = h.hesap_id
            GROUP BY h.musteri_id
        ), account_summary AS (
            SELECT musteri_id,
                   SUM(CASE WHEN typeof(bakiye) IN ('integer','real') THEN bakiye ELSE 0 END) AS total_balance,
                   SUM(CASE WHEN durum = 'Aktif' THEN 1 ELSE 0 END) AS active_accounts
            FROM dim_hesap
            GROUP BY musteri_id
        )
        SELECT m.musteri_id,
               COALESCE(ts.transaction_count, 0) AS transaction_count,
               COALESCE(ts.gross_volume, 0) AS gross_volume,
               COALESCE(ac.total_balance, 0) AS total_balance,
               COALESCE(ac.active_accounts, 0) AS active_accounts,
               ts.last_transaction
        FROM dim_musteri m
        LEFT JOIN transaction_summary ts ON ts.musteri_id = m.musteri_id
        LEFT JOIN account_summary ac ON ac.musteri_id = m.musteri_id
        ORDER BY m.musteri_id
        """
    )


def _segment_names(rows: list[dict], cluster_labels: np.ndarray) -> dict[int, str]:
    clusters = {}
    for label in {int(value) for value in cluster_labels}:
        members = [row for row, assigned in zip(rows, cluster_labels) if int(assigned) == label]
        clusters[label] = {
            "count": len(members),
            "transactions": float(np.mean([row["transaction_count"] for row in members])),
            "volume": float(np.mean([row["gross_volume"] for row in members])),
            "balance": float(np.mean([row["total_balance"] for row in members])),
            "active_accounts": float(np.mean([row["active_accounts"] for row in members])),
        }

    high_value = max(clusters, key=lambda key: clusters[key]["volume"] + clusters[key]["balance"])
    remaining = [key for key in clusters if key != high_value]
    active = max(remaining, key=lambda key: clusters[key]["transactions"] + clusters[key]["active_accounts"])
    remaining = [key for key in remaining if key != active]
    at_risk = min(remaining, key=lambda key: clusters[key]["transactions"]) if remaining else None

    names = {high_value: "High Value", active: "Active"}
    if at_risk is not None:
        names[at_risk] = "At Risk"
    for key in clusters:
        names.setdefault(key, "Low Activity")
    return names


def segment_customers(clusters: int = 4) -> dict:
    rows = _customer_features()
    if len(rows) < 4:
        raise ValueError("Segmentasyon için en az 4 müşteri kaydı gerekir.")
    cluster_count = min(max(int(clusters), 2), min(6, len(rows)))
    matrix = np.array(
        [
            [
                np.log1p(max(float(row["transaction_count"]), 0)),
                np.log1p(max(float(row["gross_volume"]), 0)),
                np.log1p(max(float(row["total_balance"]), 0)),
                np.log1p(max(float(row["active_accounts"]), 0)),
            ]
            for row in rows
        ],
        dtype=float,
    )
    scaled = StandardScaler().fit_transform(matrix)
    labels = KMeans(n_clusters=cluster_count,
                    random_state=42,
                    n_init=10).fit_predict(scaled)
    names = _segment_names(rows, labels)

    results = []
    summaries = {}
    for row, label in zip(rows, labels):
        name = names[int(label)]
        summaries.setdefault(name, {"customer_count": 0, "gross_volume": 0.0, "balance": 0.0, "transaction_count": 0})
        summary = summaries[name]
        summary["customer_count"] += 1
        summary["gross_volume"] += float(row["gross_volume"] or 0)
        summary["balance"] += float(row["total_balance"] or 0)
        summary["transaction_count"] += int(row["transaction_count"] or 0)
        results.append(
            {
                "customer_id": row["musteri_id"],
                "segment": name,
                "transaction_count": int(row["transaction_count"] or 0),
                "gross_volume": round(float(row["gross_volume"] or 0), 2),
                "total_balance": round(float(row["total_balance"] or 0), 2),
                "active_accounts": int(row["active_accounts"] or 0),
            }
        )

    for summary in summaries.values():
        summary["gross_volume"] = round(summary["gross_volume"], 2)
        summary["balance"] = round(summary["balance"], 2)
    results.sort(key=lambda item: (item["segment"], -item["gross_volume"]))
    return {
        "method": "KMeans",
        "cluster_count": cluster_count,
        "feature_names": list(FEATURE_NAMES),
        "customer_count": len(rows),
        "segments": summaries,
        "customers": results,
    }


__all__ = ["segment_customers"]
