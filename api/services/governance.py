import os
import sqlite3
from datetime import date, datetime, timezone
from datetime import datetime, timezone

from api.services.etl_monitoring import list_etl_runs
from api.services.warehouse import WAREHOUSE_PATH, WAREHOUSE_TABLES, connect_warehouse

TABLE_METADATA = {
    "dim_musteri": {
        "source": "MySQL customers + REST customers API (synthetic records split by customer cohort)",
        "grain": "Bir satır bir müşteriyi temsil eder",
        "columns": {
            "musteri_id": "Müşteri iş anahtarı",
            "ad_soyad": "Müşteri görünen adı",
            "eposta": "E-posta iletişim alanı",
            "telefon": "Telefon iletişim alanı",
            "sehir": "Müşteri şehir bilgisi",
            "segment": "Müşteri segmenti",
            "kayit_tarihi": "Müşteri kayıt tarihi",
        },
    },
    "dim_hesap": {
        "source": "MySQL accounts + REST accounts API (same source as owning customer)",
        "grain": "Bir satır bir hesabı temsil eder",
        "columns": {
            "hesap_id": "Hesap iş anahtarı",
            "musteri_id": "dim_musteri.musteri_id foreign key",
            "hesap_turu": "Hesap türü",
            "bakiye": "Güncel hesap bakiyesi",
            "acilis_tarihi": "Hesap açılış tarihi",
            "durum": "Hesap durumu",
        },
    },
    "dim_departman": {
        "source": "Synthetic expense CSV",
        "grain": "Bir satır bir departmanı temsil eder",
        "columns": {
            "departman_id": "Stabil departman surrogate key",
            "departman_adi": "Departman adı",
        },
    },
    "fact_islem": {
        "source": "MySQL transactions + REST transactions API (same source as owning customer)",
        "grain": "Bir satır bir finansal işlemi temsil eder",
        "columns": {
            "islem_id": "İşlem iş anahtarı",
            "hesap_id": "dim_hesap.hesap_id foreign key",
            "islem_tarihi": "İşlem zamanı",
            "tutar": "İşaretli işlem tutarı; brüt hacim ABS(tutar) ile hesaplanır",
            "islem_turu": "İşlem türü",
            "kanal": "İşlem kanalı",
            "aciklama": "İşlem açıklaması",
        },
    },
    "fact_gider": {
        "source": "Synthetic expense CSV",
        "grain": "Bir satır bir gider kaydını temsil eder",
        "columns": {
            "gider_id": "Gider kayıt iş anahtarı",
            "departman_id": "dim_departman.departman_id foreign key",
            "tarih": "Gider tarihi",
            "kategori": "Gider kategorisi",
            "tutar": "Gider tutarı",
            "aciklama": "Gider açıklaması",
            "onaylayan": "Onaylayan bilgisi",
            "tutar_gecerli_mi": "Kaynak tutar doğrulama bayrağı",
            "tarih_gecerli_mi": "Kaynak tarih doğrulama bayrağı",
        },
    },
}

RISK_REVIEW_INSERT_SQL = (
    "INSERT INTO risk_reviews "
    "(entity_type, entity_id, entity_name, status, reviewer, note) "
    "VALUES (?, ?, ?, ?, ?, ?)"
)
BEGIN_IMMEDIATE_SQL = "BEGIN IMMEDIATE"


def _last_updated() -> str | None:
    try:
        runs = list_etl_runs(limit=1)
        if runs:
            return runs[0].get("finished_at") or runs[0].get("started_at")
    except Exception:
        pass
    if WAREHOUSE_PATH.is_file():
        return datetime.fromtimestamp(WAREHOUSE_PATH.stat().st_mtime, timezone.utc).isoformat()
    return None


def get_data_catalog() -> dict:
    with connect_warehouse() as connection:
        catalog = []
        for table in WAREHOUSE_TABLES:
            columns = [row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')]
            metadata = TABLE_METADATA[table]
            catalog.append(
                {
                    "table": table,
                    "source": metadata["source"],
                    "grain": metadata["grain"],
                    "record_count": connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0],
                    "columns": [
                        {"name": column, "description": metadata["columns"].get(column, "Tanımlanmamış kolon")}
                        for column in columns
                    ],
                }
            )
    return {"last_updated": _last_updated(), "tables": catalog}


def get_data_lineage() -> dict:
    mappings = [
        ("MySQL customers.customer_id / REST customers.customer_id", "rename: customer_id -> musteri_id", "dim_musteri.musteri_id"),
        ("MySQL accounts.customer_id / REST accounts.customer_id", "rename: customer_id -> musteri_id", "dim_hesap.musteri_id"),
        ("MySQL transactions.amount / REST transactions.amount", "rename: amount -> tutar; numeric validation", "fact_islem.tutar"),
        ("MySQL transactions.tx_date / REST transactions.tx_date", "rename: tx_date -> islem_tarihi; date parsing", "fact_islem.islem_tarihi"),
        ("CSV/Excel gider.departman / REST expenses.department", "normalize columns; stable department key lookup", "fact_gider.departman_id -> dim_departman.departman_id"),
        ("CSV/Excel gider.tutar / REST expenses.amount", "numeric coercion; validity flag; invalid rows retained for quality analysis", "fact_gider.tutar"),
        ("SQLite fact_islem + dim_hesap + dim_musteri", "LEFT JOIN on hesap_id and musteri_id", "Customer 360 transaction metrics"),
        ("SQLite warehouse fact tables", "Analytics SQL aggregation and validation", "FastAPI analytics endpoints -> dashboard charts"),
    ]
    updated = _last_updated()
    return {
        "last_updated": updated,
        "lineage": [
            {"source": source, "transformation": transform, "destination": destination, "last_updated": updated}
            for source, transform, destination in mappings
        ],
    }


def list_customers(search: str | None = None, limit: int = 50, offset: int = 0) -> dict:
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError("limit 1-100 arasında, offset 0 veya daha büyük olmalıdır.")
    search_pattern = f"%{search.strip()}%" if search and search.strip() else None
    with connect_warehouse() as connection:
        where = "WHERE (? IS NULL OR m.ad_soyad LIKE ? OR m.eposta LIKE ? OR CAST(m.musteri_id AS TEXT) LIKE ?)"
        count = connection.execute(
            f"SELECT COUNT(*) FROM dim_musteri m {where}",
            (search_pattern, search_pattern, search_pattern, search_pattern),
        ).fetchone()[0]
        rows = connection.execute(
            f"""
            SELECT m.musteri_id, m.ad_soyad, m.eposta, m.telefon, m.sehir, m.segment, m.kayit_tarihi,
                   COUNT(DISTINCT h.hesap_id) AS account_count,
                   COALESCE(SUM(CASE WHEN typeof(h.bakiye) IN ('integer','real') THEN h.bakiye ELSE 0 END), 0) AS total_balance,
                   CASE
                       WHEN COALESCE(SUM(CASE WHEN typeof(h.bakiye) IN ('integer','real') THEN h.bakiye ELSE 0 END), 0) >= 500000 THEN 'high'
                       WHEN COALESCE(SUM(CASE WHEN typeof(h.bakiye) IN ('integer','real') THEN h.bakiye ELSE 0 END), 0) >= 250000 THEN 'medium'
                       ELSE 'low'
                   END AS risk_level,
                   CASE
                       WHEN COALESCE(SUM(CASE WHEN typeof(h.bakiye) IN ('integer','real') THEN h.bakiye ELSE 0 END), 0) >= 500000 THEN 'Durdur / İncele'
                       WHEN COALESCE(SUM(CASE WHEN typeof(h.bakiye) IN ('integer','real') THEN h.bakiye ELSE 0 END), 0) >= 250000 THEN 'İnceleme Gerekli'
                       ELSE 'Takip Et'
                   END AS recommended_action
            FROM dim_musteri m
            LEFT JOIN dim_hesap h ON h.musteri_id = m.musteri_id
            {where}
            GROUP BY m.musteri_id
            ORDER BY m.musteri_id
            LIMIT ? OFFSET ?
            """,
            (search_pattern, search_pattern, search_pattern, search_pattern, limit, offset),
        ).fetchall()
    return {"total": count, "limit": limit, "offset": offset, "items": [dict(row) for row in rows]}


def list_accounts(search: str | None = None, limit: int = 50, offset: int = 0) -> dict:
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError("limit 1-100 arasında, offset 0 veya daha büyük olmalıdır.")
    search_pattern = f"%{search.strip()}%" if search and search.strip() else None
    where = "WHERE (? IS NULL OR m.ad_soyad LIKE ? OR h.hesap_turu LIKE ? OR h.durum LIKE ? OR CAST(h.hesap_id AS TEXT) LIKE ?)"
    parameters = (search_pattern, search_pattern, search_pattern, search_pattern, search_pattern)
    with connect_warehouse() as connection:
        total = connection.execute(
            f"SELECT COUNT(*) FROM dim_hesap h LEFT JOIN dim_musteri m ON m.musteri_id=h.musteri_id {where}",
            parameters,
        ).fetchone()[0]
        rows = connection.execute(
            f"""
            SELECT h.hesap_id, h.musteri_id, m.ad_soyad AS customer_name,
                   h.hesap_turu, h.bakiye, h.acilis_tarihi, h.durum,
                   CASE
                       WHEN h.durum = 'Pasif' OR ABS(CAST(COALESCE(h.bakiye, 0) AS REAL)) >= 500000 THEN 'high'
                       WHEN h.durum = 'Beklemede' OR ABS(CAST(COALESCE(h.bakiye, 0) AS REAL)) >= 250000 THEN 'medium'
                       ELSE 'low'
                   END AS risk_level,
                   CASE
                       WHEN h.durum = 'Pasif' OR ABS(CAST(COALESCE(h.bakiye, 0) AS REAL)) >= 500000 THEN 'Durdur / İncele'
                       WHEN h.durum = 'Beklemede' OR ABS(CAST(COALESCE(h.bakiye, 0) AS REAL)) >= 250000 THEN 'İnceleme Gerekli'
                       ELSE 'Takip Et'
                   END AS recommended_action
            FROM dim_hesap h
            LEFT JOIN dim_musteri m ON m.musteri_id = h.musteri_id
            {where}
            ORDER BY h.hesap_id LIMIT ? OFFSET ?
            """,
            (*parameters, limit, offset),
        ).fetchall()
    return {"total": total, "limit": limit, "offset": offset, "items": [dict(row) for row in rows]}


def get_monthly_revenue() -> list[dict]:
    with connect_warehouse() as connection:
        rows = connection.execute(
            """
            SELECT strftime('%Y-%m', islem_tarihi) AS month,
                   ROUND(SUM(CASE WHEN typeof(tutar) IN ('integer','real') AND tutar > 0 THEN tutar ELSE 0 END), 2) AS revenue_proxy,
                   COUNT(*) AS transaction_count
            FROM fact_islem
            WHERE strftime('%Y-%m', islem_tarihi) IS NOT NULL
            GROUP BY month ORDER BY month
            """
        ).fetchall()
    return [dict(row) for row in rows]


def get_customer_360(customer_id: int) -> dict | None:
    with connect_warehouse() as connection:
        customer = connection.execute(
            "SELECT * FROM dim_musteri WHERE musteri_id = ?",
            (customer_id,),
        ).fetchone()
        if not customer:
            return None
        accounts = connection.execute(
            """
            SELECT hesap_id, hesap_turu, bakiye, acilis_tarihi, durum
            FROM dim_hesap WHERE musteri_id = ? ORDER BY hesap_id
            """,
            (customer_id,),
        ).fetchall()
        account_ids = [row["hesap_id"] for row in accounts]
        if account_ids:
            placeholders = ",".join("?" for _ in account_ids)
            transaction_summary = connection.execute(
                f"""
                SELECT COUNT(*) AS transaction_count,
                       SUM(CASE WHEN typeof(tutar) IN ('integer','real') THEN ABS(tutar) ELSE 0 END) AS gross_volume,
                       MAX(CASE WHEN strftime('%Y-%m-%d', islem_tarihi) IS NOT NULL THEN islem_tarihi END) AS last_transaction
                FROM fact_islem WHERE hesap_id IN ({placeholders})
                """,
                account_ids,
            ).fetchone()
            recent_transactions = connection.execute(
                f"""
                SELECT islem_id, islem_tarihi, tutar, islem_turu, kanal
                FROM fact_islem WHERE hesap_id IN ({placeholders})
                ORDER BY islem_tarihi DESC, islem_id DESC LIMIT 10
                """,
                account_ids,
            ).fetchall()
        else:
            transaction_summary = {"transaction_count": 0, "gross_volume": 0, "last_transaction": None}
            recent_transactions = []

        account_balance = sum(row["bakiye"] for row in accounts if _safe_numeric(row["bakiye"]))
        transaction_count = transaction_summary["transaction_count"] or 0
        last_transaction = transaction_summary["last_transaction"]

    recency_days = None
    if last_transaction:
        try:
            recency_days = (date.today() - datetime.fromisoformat(str(last_transaction)[:10]).date()).days
        except ValueError:
            recency_days = None
    if recency_days is None:
        risk_label, risk_score = "Veri yetersiz", None
    elif recency_days >= 180:
        risk_label, risk_score = "Yüksek aktivite riski", min(0.99, 0.7 + (recency_days - 180) / 1000)
    elif recency_days >= 90:
        risk_label, risk_score = "Orta aktivite riski", 0.4 + (recency_days - 90) / 300
    else:
        risk_label, risk_score = "Düşük aktivite riski", max(0.05, recency_days / 300)

    return {
        "customer": dict(customer),
        "accounts": [dict(row) for row in accounts],
        "summary": {
            "account_count": len(accounts),
            "total_balance": round(account_balance, 2),
            "transaction_count": transaction_count,
            "gross_transaction_volume": round(transaction_summary["gross_volume"] or 0, 2),
            "last_transaction": last_transaction,
        },
        "activity_risk": {
            "label": risk_label,
            "score": round(risk_score, 3) if risk_score is not None else None,
            "recency_days": recency_days,
            "method": "İşlem recency eşiklerine dayalı aktivite ön taraması; doğrulanmış churn tahmini değildir.",
        },
        "recent_transactions": [dict(row) for row in recent_transactions],
        "anomaly_review": {"status": "Bu fazda müşteri bazında anomaly skoru bağlı değil."},
    }


def _safe_numeric(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


RISK_STATUS_MAP = {
    "customer": {
        "normal": "normal",
        "approved": "normal",
        "ok": "normal",
        "review": "review_required",
        "review_required": "review_required",
        "pending_review": "review_required",
        "restricted": "restricted",
        "block": "blocked",
        "blocked": "blocked",
    },
    "transaction": {
        "approved": "approved",
        "approve": "approved",
        "ok": "approved",
        "review": "review_required",
        "review_required": "review_required",
        "pending_review": "pending_review",
        "rejected": "rejected",
        "reject": "rejected",
        "flagged": "review_required",
    },
}


def _normalized_risk_status(entity_type: str, status: str | None) -> str:
    key = (status or "").strip().lower()
    mapped = RISK_STATUS_MAP.get(entity_type, {}).get(key, key or "review_required")
    if mapped in {"approved", "normal", "review_required", "pending_review", "rejected", "restricted", "blocked"}:
        return mapped
    return "review_required"


def _ensure_risk_tracking_columns() -> None:
    with connect_warehouse(write=True) as connection:
        for table, fields in {
            "dim_musteri": {
                "risk_status": "TEXT DEFAULT 'normal'",
                "risk_level": "TEXT DEFAULT 'low'",
                "review_required": "INTEGER DEFAULT 0",
                "review_note": "TEXT",
                "reviewed_by": "TEXT",
                "reviewed_at": "TEXT",
            },
            "fact_islem": {
                "risk_status": "TEXT DEFAULT 'approved'",
                "risk_level": "TEXT DEFAULT 'low'",
                "approval_required": "INTEGER DEFAULT 0",
                "review_note": "TEXT",
                "reviewed_by": "TEXT",
                "reviewed_at": "TEXT",
            },
        }.items():
            existing = {row[1] for row in connection.execute(f'PRAGMA table_info("{table}")').fetchall()}
            for field_name, definition in fields.items():
                if field_name not in existing:
                    connection.execute(f'ALTER TABLE "{table}" ADD COLUMN "{field_name}" {definition}')

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS risk_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entity_type TEXT NOT NULL,
                entity_id INTEGER NOT NULL,
                entity_name TEXT,
                status TEXT NOT NULL,
                reviewer TEXT,
                note TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.commit()


def update_customer_risk_status(customer_id: int, status: str, reviewer: str | None = None, note: str | None = None) -> dict:
    _ensure_risk_tracking_columns()
    if customer_id is None:
        raise ValueError("Müşteri numarası gereklidir.")
    normalized = _normalized_risk_status("customer", status)
    review_required = int(normalized in {"review_required", "restricted", "blocked"})
    with connect_warehouse(write=True) as connection:
        connection.execute(
            """
            UPDATE dim_musteri
            SET risk_status = ?,
                risk_level = CASE
                    WHEN ? = 'blocked' THEN 'high'
                    WHEN ? = 'restricted' THEN 'high'
                    WHEN ? = 'review_required' THEN 'medium'
                    ELSE 'low'
                END,
                review_required = ?,
                review_note = COALESCE(?, review_note),
                reviewed_by = COALESCE(?, reviewed_by),
                reviewed_at = CURRENT_TIMESTAMP
            WHERE musteri_id = ?
            """,
            (normalized, normalized, normalized, normalized, review_required, note, reviewer, customer_id),
        )
        updated_row = connection.execute("SELECT changes() AS updated").fetchone()
        if (updated_row[0] if updated_row else 0) == 0:
            raise ValueError(f"Müşteri #{customer_id} bulunamadı.")
        customer_name = connection.execute("SELECT ad_soyad FROM dim_musteri WHERE musteri_id = ?", (customer_id,)).fetchone()
        connection.execute(
            RISK_REVIEW_INSERT_SQL,
            ("customer", customer_id, customer_name[0] if customer_name else None, normalized, reviewer, note),
        )
        connection.commit()
    return {
        "entity": "customer",
        "entity_id": customer_id,
        "status": normalized,
        "review_required": bool(review_required),
        "reviewer": reviewer,
        "note": note,
    }


def update_transaction_risk_status(transaction_id: int, status: str, reviewer: str | None = None, note: str | None = None) -> dict:
    _ensure_risk_tracking_columns()
    if transaction_id is None:
        raise ValueError("İşlem numarası gereklidir.")
    normalized = _normalized_risk_status("transaction", status)
    approval_required = int(normalized in {"approved", "review_required", "pending_review", "rejected"})
    with connect_warehouse(write=True) as connection:
        connection.execute(
            """
            UPDATE fact_islem
            SET risk_status = ?,
                risk_level = CASE
                    WHEN ? = 'rejected' THEN 'high'
                    WHEN ? = 'review_required' THEN 'medium'
                    WHEN ? = 'pending_review' THEN 'medium'
                    ELSE 'low'
                END,
                approval_required = ?,
                review_note = COALESCE(?, review_note),
                reviewed_by = COALESCE(?, reviewed_by),
                reviewed_at = CURRENT_TIMESTAMP
            WHERE islem_id = ?
            """,
            (normalized, normalized, normalized, normalized, approval_required, note, reviewer, transaction_id),
        )
        updated_row = connection.execute("SELECT changes() AS updated").fetchone()
        if (updated_row[0] if updated_row else 0) == 0:
            raise ValueError(f"İşlem #{transaction_id} bulunamadı.")
        transaction_meta = connection.execute("SELECT musteri_id FROM fact_islem WHERE islem_id = ?", (transaction_id,)).fetchone()
        connection.execute(
            RISK_REVIEW_INSERT_SQL,
            ("transaction", transaction_id, f"Müşteri #{transaction_meta[0] if transaction_meta else 'bilinmiyor'}", normalized, reviewer, note),
        )
        connection.commit()
    return {
        "entity": "transaction",
        "entity_id": transaction_id,
        "status": normalized,
        "approval_required": bool(approval_required),
        "reviewer": reviewer,
        "note": note,
    }


_ensure_risk_tracking_columns()