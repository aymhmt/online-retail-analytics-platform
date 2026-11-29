from collections import defaultdict

from fastapi import APIRouter, HTTPException

from api.services.warehouse import fetch_all, fetch_one

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _warehouse_response(query):
    try:
        return query()
    except OSError:
        raise HTTPException(status_code=503, detail="Veri ambarı kullanılamıyor.") from None


@router.get("/kpis", responses={503: {"description": "Veri ambarı kullanılamıyor."}})

def get_kpis():
    return _warehouse_response(
        lambda: fetch_one(
            """
            SELECT
                (SELECT COUNT(*) FROM dim_musteri) AS customer_count,
                (SELECT COUNT(*) FROM dim_hesap) AS account_count,
                (SELECT COUNT(*) FROM fact_islem) AS transaction_count,
                (SELECT COALESCE(ROUND(SUM(tutar), 2), 0) FROM fact_islem) AS transaction_volume,
                (SELECT COALESCE(ROUND(SUM(ABS(CASE
                    WHEN typeof(tutar) IN ('integer', 'real') THEN tutar ELSE 0 END)), 2), 0)
                 FROM fact_islem) AS gross_transaction_volume,
                (SELECT COUNT(*) FROM fact_gider
                 WHERE tutar_gecerli_mi = 1 AND tarih_gecerli_mi = 1) AS valid_expense_count,
                (SELECT COALESCE(ROUND(SUM(tutar), 2), 0) FROM fact_gider
                 WHERE tutar_gecerli_mi = 1 AND tarih_gecerli_mi = 1) AS valid_expense_total
            """
        )
    )


@router.get(
    "/transactions/monthly",
    responses={503: {"description": "Veri ambarı kullanılamıyor."}},
)

def get_monthly_transactions():
    return _warehouse_response(
        lambda: fetch_all(
            """
            SELECT strftime('%Y-%m', islem_tarihi) AS month,
                   COUNT(*) AS transaction_count,
                   ROUND(SUM(tutar), 2) AS total_amount
            FROM fact_islem
                        WHERE islem_tarihi IS NOT NULL
                            AND strftime('%Y-%m', islem_tarihi) IS NOT NULL
            GROUP BY month
            ORDER BY month
            """
        )
    )

@router.get(
    "/transactions/by-channel",
    responses={503: {"description": "Veri ambarı kullanılamıyor."}},
)
def get_transactions_by_channel():
    return _warehouse_response(
        lambda: fetch_all(
            """
            SELECT kanal AS channel, COUNT(*) AS transaction_count,
                   ROUND(SUM(tutar), 2) AS total_amount
            FROM fact_islem
            GROUP BY kanal
            ORDER BY total_amount DESC
            """
        )
    )


@router.get("/customers/by-city", responses={503: {"description": "Veri ambarı kullanılamıyor."}})
def get_customers_by_city():
    return _warehouse_response(
        lambda: fetch_all(
            """
            WITH city_counts AS (
                SELECT COALESCE(NULLIF(TRIM(sehir), ''), 'Eksik / bilinmiyor') AS category,
                       COUNT(*) AS item_count
                FROM dim_musteri
                GROUP BY category
            ), ranked_cities AS (
                SELECT category, item_count,
                       ROW_NUMBER() OVER (ORDER BY item_count DESC, category) AS rank_number
                FROM city_counts
            )
            SELECT category, item_count
            FROM ranked_cities
            WHERE rank_number <= 11
            UNION ALL
            SELECT 'Diğer şehirler' AS category, SUM(item_count) AS item_count
            FROM ranked_cities
            WHERE rank_number > 11
            HAVING SUM(item_count) IS NOT NULL
            ORDER BY item_count DESC
            """
        )
    )


@router.get("/customers/by-segment", responses={503: {"description": "Veri ambarı kullanılamıyor."}})
def get_customers_by_segment():
    return _warehouse_response(
        lambda: fetch_all(
            """
            SELECT COALESCE(NULLIF(TRIM(segment), ''), 'Eksik / bilinmiyor') AS category,
                   COUNT(*) AS item_count
            FROM dim_musteri
            GROUP BY category
            ORDER BY item_count DESC, category
            """
        )
    )


@router.get("/customers/growth", responses={503: {"description": "Veri ambarı kullanılamıyor."}})
def get_customer_growth():
    return _warehouse_response(
        lambda: fetch_all(
            """
            SELECT strftime('%Y-%m', kayit_tarihi) AS month,
                   COUNT(*) AS new_customers,
                   SUM(COUNT(*)) OVER (ORDER BY strftime('%Y-%m', kayit_tarihi)) AS cumulative_customers
            FROM dim_musteri
            WHERE strftime('%Y-%m', kayit_tarihi) IS NOT NULL
            GROUP BY month ORDER BY month
            """
        )
    )


@router.get("/customers/activity", responses={503: {"description": "Veri ambarı kullanılamıyor."}})
def get_customer_activity():
    return _warehouse_response(
        lambda: fetch_all(
            """
            WITH last_activity AS (
                SELECT h.musteri_id, MAX(date(t.islem_tarihi)) AS last_transaction
                FROM dim_hesap h LEFT JOIN fact_islem t ON t.hesap_id = h.hesap_id
                GROUP BY h.musteri_id
            )
            SELECT COALESCE(m.segment, 'Eksik / bilinmiyor') AS segment,
                   COUNT(*) AS customer_count,
                   SUM(CASE WHEN date(a.last_transaction) >= date('now', '-30 days') THEN 1 ELSE 0 END) AS active_30_days,
                   SUM(CASE WHEN date(a.last_transaction) >= date('now', '-90 days') THEN 1 ELSE 0 END) AS active_90_days,
                   SUM(CASE WHEN a.last_transaction IS NULL OR date(a.last_transaction) < date('now', '-90 days') THEN 1 ELSE 0 END) AS inactive_90_days
            FROM dim_musteri m LEFT JOIN last_activity a ON a.musteri_id = m.musteri_id
            GROUP BY segment ORDER BY customer_count DESC
            """
        )
    )


@router.get(
    "/customers/cohorts",
    responses={
        422: {"description": "max_age_months ve cohort_months 1-36 arasında olmalıdır."},
        503: {"description": "Veri ambarı kullanılamıyor."},
    },
)
def get_customer_cohorts(max_age_months: int = 12, cohort_months: int = 18):
    if not 1 <= max_age_months <= 36 or not 1 <= cohort_months <= 36:
        raise HTTPException(status_code=422, detail="max_age_months ve cohort_months 1-36 arasında olmalıdır.")
    return _warehouse_response(
        lambda: fetch_all(
            """
            WITH customer_cohorts AS (
                SELECT musteri_id, strftime('%Y-%m', kayit_tarihi) AS cohort_month
                FROM dim_musteri WHERE strftime('%Y-%m', kayit_tarihi) IS NOT NULL
            ), customer_activity AS (
                SELECT DISTINCT h.musteri_id, strftime('%Y-%m', t.islem_tarihi) AS activity_month
                FROM dim_hesap h JOIN fact_islem t ON t.hesap_id = h.hesap_id
                WHERE strftime('%Y-%m', t.islem_tarihi) IS NOT NULL
            ), cohort_sizes AS (
                SELECT cohort_month, COUNT(*) AS cohort_size
                FROM customer_cohorts GROUP BY cohort_month
            ), cohort_activity AS (
                SELECT c.cohort_month, a.activity_month,
                       (CAST(substr(a.activity_month, 1, 4) AS INTEGER) - CAST(substr(c.cohort_month, 1, 4) AS INTEGER)) * 12
                       + CAST(substr(a.activity_month, 6, 2) AS INTEGER) - CAST(substr(c.cohort_month, 6, 2) AS INTEGER) AS month_age,
                       COUNT(DISTINCT c.musteri_id) AS active_customers
                FROM customer_cohorts c JOIN customer_activity a ON a.musteri_id = c.musteri_id
                GROUP BY c.cohort_month, a.activity_month
            )
            SELECT a.cohort_month, a.activity_month, a.month_age, s.cohort_size,
                   a.active_customers,
                   ROUND(100.0 * a.active_customers / s.cohort_size, 2) AS retention_pct
            FROM cohort_activity a JOIN cohort_sizes s ON s.cohort_month = a.cohort_month
                        WHERE a.month_age BETWEEN 0 AND ?
                            AND a.cohort_month >= strftime('%Y-%m', date('now', 'start of month', printf('-%d months', ? - 1)))
            ORDER BY a.cohort_month, a.month_age
            """,
            (max_age_months, cohort_months),
        )
    )


@router.get("/customers/clv", responses={503: {"description": "Veri ambarı kullanılamıyor."}})
def get_customer_lifetime_value_proxy():
    rows = _warehouse_response(
        lambda: fetch_all(
            """
            WITH customer_value AS (
                SELECT m.musteri_id, COALESCE(m.segment, 'Eksik / bilinmiyor') AS segment,
                       SUM(CASE WHEN typeof(t.tutar) IN ('integer','real') AND t.tutar > 0 THEN t.tutar ELSE 0 END) AS historical_value
                FROM dim_musteri m
                LEFT JOIN dim_hesap h ON h.musteri_id = m.musteri_id
                LEFT JOIN fact_islem t ON t.hesap_id = h.hesap_id
                GROUP BY m.musteri_id, m.segment
            )
            SELECT segment, musteri_id, COALESCE(historical_value, 0) AS historical_value
            FROM customer_value ORDER BY segment
            """
        )
    )
    from statistics import median

    groups: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        groups[row["segment"]].append(float(row["historical_value"] or 0))
    summaries = [
        {
            "segment": segment,
            "customer_count": len(values),
            "historical_value_total": round(sum(values), 2),
            "historical_value_average": round(sum(values) / len(values), 2) if values else 0,
            "historical_value_median": round(median(values), 2) if values else 0,
        }
        for segment, values in groups.items()
    ]
    summaries.sort(key=lambda item: item["historical_value_average"], reverse=True)
    return {
        "metric": "historical_positive_transaction_value_proxy",
        "caveat": "Bu metrik gerçekleşmiş pozitif işlem tutarlarının müşteri başına özetidir; geleceğe dönük veya muhasebeleştirilmiş Customer Lifetime Value değildir.",
        "segments": summaries,
    }


@router.get("/accounts/by-type", responses={503: {"description": "Veri ambarı kullanılamıyor."}})
def get_accounts_by_type():
    return _warehouse_response(
        lambda: fetch_all(
            """
            SELECT COALESCE(NULLIF(TRIM(hesap_turu), ''), 'Eksik / bilinmiyor') AS category,
                   COUNT(*) AS item_count,
                   ROUND(SUM(CASE WHEN typeof(bakiye) IN ('integer', 'real') THEN bakiye ELSE 0 END), 2) AS balance_total
            FROM dim_hesap
            GROUP BY category
            ORDER BY item_count DESC, category
            """
        )
    )


@router.get("/accounts/by-status", responses={503: {"description": "Veri ambarı kullanılamıyor."}})
def get_accounts_by_status():
    return _warehouse_response(
        lambda: fetch_all(
            """
            SELECT COALESCE(NULLIF(TRIM(durum), ''), 'Eksik / bilinmiyor') AS category,
                   COUNT(*) AS item_count
            FROM dim_hesap
            GROUP BY category
            ORDER BY item_count DESC, category
            """
        )
    )


@router.get("/transactions/by-type", responses={503: {"description": "Veri ambarı kullanılamıyor."}})
def get_transactions_by_type():
    return _warehouse_response(
        lambda: fetch_all(
            """
            SELECT COALESCE(NULLIF(TRIM(islem_turu), ''), 'Eksik / bilinmiyor') AS category,
                   COUNT(*) AS item_count,
                   ROUND(SUM(ABS(CASE WHEN typeof(tutar) IN ('integer', 'real') THEN tutar ELSE 0 END)), 2) AS amount_total
            FROM fact_islem
            GROUP BY category
            ORDER BY amount_total DESC
            """
        )
    )


@router.get("/expenses/by-category", responses={503: {"description": "Veri ambarı kullanılamıyor."}})
def get_expenses_by_category():
    return _warehouse_response(
        lambda: fetch_all(
            """
            SELECT COALESCE(NULLIF(TRIM(kategori), ''), 'Eksik / bilinmiyor') AS category,
                   COUNT(*) AS item_count,
                   ROUND(SUM(tutar), 2) AS amount_total
            FROM fact_gider
            WHERE tutar_gecerli_mi = 1 AND tarih_gecerli_mi = 1
            GROUP BY category
            ORDER BY amount_total DESC
            LIMIT 12
            """
        )
    )


@router.get(
    "/transactions/recent",
    responses={
        422: {"description": "limit 1 ile 100 arasında olmalıdır."},
        503: {"description": "Veri ambarı kullanılamıyor."},
    },
)
def get_recent_transactions(limit: int = 20):
    if not 1 <= limit <= 100:
        raise HTTPException(status_code=422, detail="limit 1 ile 100 arasında olmalıdır.")
    return _warehouse_response(
        lambda: fetch_all(
            """
            SELECT t.islem_id AS transaction_id,
                   t.islem_tarihi AS transaction_date,
                   COALESCE(m.ad_soyad, 'Bilinmeyen müşteri') AS customer_name,
                   COALESCE(t.islem_turu, 'Eksik / bilinmiyor') AS transaction_type,
                   COALESCE(t.kanal, 'Eksik / bilinmiyor') AS channel,
                   t.tutar AS amount
            FROM fact_islem AS t
            LEFT JOIN dim_hesap AS h ON h.hesap_id = t.hesap_id
            LEFT JOIN dim_musteri AS m ON m.musteri_id = h.musteri_id
            WHERE strftime('%Y-%m-%d', t.islem_tarihi) IS NOT NULL
            ORDER BY t.islem_tarihi DESC, t.islem_id DESC
            LIMIT ?
            """,
            (limit,),
        )
    )


@router.get(
    "/expenses/by-department",
    responses={503: {"description": "Veri ambarı kullanılamıyor."}},
)
def get_expenses_by_department():
    return _warehouse_response(
        lambda: fetch_all(
            """
            SELECT d.departman_adi AS department,
                   COUNT(*) AS expense_count,
                   ROUND(SUM(g.tutar), 2) AS total_amount
            FROM fact_gider AS g
            JOIN dim_departman AS d ON d.departman_id = g.departman_id
            WHERE g.tutar_gecerli_mi = 1 AND g.tarih_gecerli_mi = 1
            GROUP BY d.departman_adi
            ORDER BY total_amount DESC
            """
        )
    )