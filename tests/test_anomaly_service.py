import json
import sqlite3
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.routes import ml as ml_routes
from api.services import governance as governance_service
from ml.anomaly import service as anomaly_service
from ml.churn import service as churn_service
from scripts import build_data_warehouse as warehouse_builder


def test_risk_status_updates_are_persisted_in_warehouse(tmp_path, monkeypatch):
    db_path = tmp_path / "risk_warehouse.db"
    with sqlite3.connect(db_path) as connection:
        connection.execute("CREATE TABLE dim_musteri (musteri_id INTEGER PRIMARY KEY, ad_soyad TEXT, segment TEXT)")
        connection.execute("CREATE TABLE fact_islem (islem_id INTEGER PRIMARY KEY, hesap_id INTEGER, musteri_id INTEGER, islem_tarihi TEXT, tutar REAL, islem_turu TEXT, kanal TEXT)")
        connection.execute("INSERT INTO dim_musteri (musteri_id, ad_soyad, segment) VALUES (7, 'Riskli Müşteri', 'SME')")
        connection.execute("INSERT INTO fact_islem (islem_id, hesap_id, musteri_id, islem_tarihi, tutar, islem_turu, kanal) VALUES (44, 10, 7, '2026-10-07T12:00:00', 50000, 'transfer', 'mobil')")

    monkeypatch.setattr(governance_service, "WAREHOUSE_PATH", db_path)
    monkeypatch.setattr(governance_service, "connect_warehouse", lambda write=False: sqlite3.connect(db_path, timeout=10))

    governance_service.update_customer_risk_status(7, "review_required", reviewer="analist", note="Yüksek tutar ve pasif müşteri")
    governance_service.update_transaction_risk_status(44, "approved", reviewer="manager", note="Onaylandı")

    with sqlite3.connect(db_path) as connection:
        customer = connection.execute("SELECT risk_status, review_required, reviewed_by FROM dim_musteri WHERE musteri_id = 7").fetchone()
        transaction = connection.execute("SELECT risk_status, approval_required, reviewed_by FROM fact_islem WHERE islem_id = 44").fetchone()
        review_rows = connection.execute("SELECT entity_type, entity_id, status FROM risk_reviews").fetchall()

    assert customer[0] == "review_required"
    assert customer[1] == 1
    assert transaction[0] == "approved"
    assert transaction[1] == 1
    assert any(row[0] == "customer" and row[1] == 7 for row in review_rows)
    assert any(row[0] == "transaction" and row[1] == 44 for row in review_rows)


def test_destructive_risk_routes_are_not_exposed():
    paths = app.openapi()["paths"]

    assert "/api/risk/transactions/{transaction_id}/delete" not in paths
    assert "/api/risk/accounts/{account_id}/close" not in paths
    assert "/api/risk/customers/{customer_id}/delete" not in paths
    assert "/api/risk/transactions/{transaction_id}/status" in paths
    assert "/api/risk/customers/{customer_id}/status" in paths


def test_dashboard_assets_use_cache_busting():
    client = TestClient(app)

    response = client.get("/customers")

    assert response.status_code == 200
    assert "/assets/styles.css?v=" in response.text
    assert "/assets/app.js?v=" in response.text


def _synthetic_transactions():
    rows = []
    for idx in range(1, 26):
        amount = 1250 + idx * 30
        rows.append(
            {
                "islem_id": idx,
                "hesap_id": 10 + (idx % 5),
                "islem_tarihi": f"2026-10-{(idx % 28) + 1:02d}T12:00:00",
                "tutar": amount,
                "islem_turu": "transfer",
                "kanal": "mobil",
            }
        )
    rows[0]["tutar"] = 25000
    rows[1]["tutar"] = 22000
    rows[2]["tutar"] = 21000
    rows[3]["tutar"] = 20000
    return rows


def test_anomaly_results_include_customer_context(tmp_path, monkeypatch):
    transaction_rows = _synthetic_transactions()
    customer_rows = {
        11: {"musteri_id": 101, "ad_soyad": "Ayşe Demir", "segment": "Premium"},
        12: {"musteri_id": 102, "ad_soyad": "Mehmet Yılmaz", "segment": "Retail"},
        13: {"musteri_id": 103, "ad_soyad": "Zeynep Arslan", "segment": "Commercial"},
        14: {"musteri_id": 104, "ad_soyad": "Eren Korkmaz", "segment": "SME"},
        15: {"musteri_id": 105, "ad_soyad": "Selin Toprak", "segment": "Premium"},
    }
    account_rows = {
        11: {"hesap_id": 11, "musteri_id": 101, "hesap_turu": "Vadesiz", "durum": "Aktif"},
        12: {"hesap_id": 12, "musteri_id": 102, "hesap_turu": "Vadesiz", "durum": "Aktif"},
        13: {"hesap_id": 13, "musteri_id": 103, "hesap_turu": "Yatırım", "durum": "Aktif"},
        14: {"hesap_id": 14, "musteri_id": 104, "hesap_turu": "Vadesiz", "durum": "Aktif"},
        15: {"hesap_id": 15, "musteri_id": 105, "hesap_turu": "Vadesiz", "durum": "Pasif"},
    }

    def fake_fetch_all(sql, parameters=()):
        query = sql.lower()
        if "from fact_islem" in query:
            return transaction_rows
        if "from dim_hesap" in query:
            return list(account_rows.values())
        if "from dim_musteri" in query:
            return list(customer_rows.values())
        return []

    monkeypatch.setattr(anomaly_service, "fetch_all", fake_fetch_all)
    snapshot_path = tmp_path / "anomaly_snapshot.db"
    monkeypatch.setattr(
        anomaly_service,
        "connect_warehouse",
        lambda write=False: sqlite3.connect(snapshot_path),
    )

    result = anomaly_service.detect_transaction_anomalies(limit=5)

    assert result["results"]
    first = result["results"][0]
    assert "customer_id" in first
    assert "customer_name" in first
    assert "account_type" in first
    assert "customer_segment" in first
    assert "recommended_action" in first
    assert first["customer_id"] in {101, 102, 103, 104, 105}
    assert first["recommended_action"] in {"Durdur / İncele", "İnceleme Gerekli", "Takip Et"}


def test_anomaly_rescan_keeps_assessed_risks_stable_when_source_row_disappears(tmp_path, monkeypatch):
    transactions = _synthetic_transactions()
    accounts = [
        {"hesap_id": account_id, "musteri_id": account_id, "hesap_turu": "Vadesiz", "durum": "Aktif"}
        for account_id in range(11, 16)
    ]
    customers = [
        {"musteri_id": customer_id, "customer_name": f"Müşteri {customer_id}", "customer_segment": "Retail"}
        for customer_id in range(11, 16)
    ]

    def fake_fetch_all(sql, parameters=()):
        query = sql.lower()
        if "from fact_islem" in query:
            return transactions
        if "from dim_hesap" in query:
            return accounts
        if "from dim_musteri" in query:
            return customers
        return []

    monkeypatch.setattr(anomaly_service, "fetch_all", fake_fetch_all)
    snapshot_path = tmp_path / "stable_anomaly_snapshot.db"
    monkeypatch.setattr(
        anomaly_service,
        "connect_warehouse",
        lambda write=False: sqlite3.connect(snapshot_path),
    )

    initial = anomaly_service.detect_transaction_anomalies(limit=500)
    initial_high_ids = {
        row["transaction_id"]
        for row in initial["results"]
        if row["risk_level"] == "high"
    }
    assert initial_high_ids

    missing_transaction_id = next(iter(initial_high_ids))
    transactions[:] = [
        row for row in transactions
        if row["islem_id"] != missing_transaction_id
    ]
    rescanned = anomaly_service.detect_transaction_anomalies(limit=500)
    rescanned_high_ids = {
        row["transaction_id"]
        for row in rescanned["results"]
        if row["risk_level"] == "high"
    }

    assert rescanned["risk_level_counts"]["high"] == initial["risk_level_counts"]["high"] - 1
    assert rescanned_high_ids == initial_high_ids - {missing_transaction_id}


def test_etl_transaction_refresh_clears_anomaly_assessment_snapshot(tmp_path, monkeypatch):
    db_path = tmp_path / "etl_anomaly_refresh.db"
    with sqlite3.connect(db_path) as connection:
        connection.execute("CREATE TABLE fact_islem (islem_id INTEGER PRIMARY KEY, tutar REAL)")
        connection.execute("INSERT INTO fact_islem (islem_id, tutar) VALUES (1, 100)")
        connection.execute(
            "CREATE TABLE transaction_anomaly_assessments "
            "(transaction_id TEXT PRIMARY KEY, assessment_version INTEGER NOT NULL, is_anomaly INTEGER NOT NULL, payload TEXT)"
        )
        connection.execute(
            "INSERT INTO transaction_anomaly_assessments VALUES ('1', 1, 0, NULL)"
        )
        connection.execute(
            "CREATE TABLE churn_customer_assessments "
            "(customer_id TEXT PRIMARY KEY, assessment_version INTEGER NOT NULL, payload TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO churn_customer_assessments VALUES ('7', 1, '{}')"
        )
        connection.execute(
            "CREATE TABLE churn_assessment_metadata "
            "(id INTEGER PRIMARY KEY, assessment_version INTEGER NOT NULL, payload TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO churn_assessment_metadata VALUES (1, 1, '{}')"
        )

    monkeypatch.setattr(warehouse_builder, "OUTPUT_DB", db_path)

    warehouse_builder.write_warehouse_tables(
        {"fact_islem": (pd.DataFrame({"islem_id": [1], "tutar": [150]}), "islem_id")}
    )

    with sqlite3.connect(db_path) as connection:
        assessment_count = connection.execute(
            "SELECT COUNT(*) FROM transaction_anomaly_assessments"
        ).fetchone()[0]
        churn_assessment_count = connection.execute(
            "SELECT COUNT(*) FROM churn_customer_assessments"
        ).fetchone()[0]
        churn_metadata_count = connection.execute(
            "SELECT COUNT(*) FROM churn_assessment_metadata"
        ).fetchone()[0]
        transaction_amount = connection.execute(
            "SELECT tutar FROM fact_islem WHERE islem_id = 1"
        ).fetchone()[0]

    assert assessment_count == 0
    assert churn_assessment_count == 0
    assert churn_metadata_count == 0
    assert transaction_amount == 150


def test_warehouse_snapshot_replaces_duplicate_dimension_rows_and_enforces_unique_ids(tmp_path, monkeypatch):
    db_path = tmp_path / "dimension_duplicates.db"
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            "CREATE TABLE dim_musteri (musteri_id INTEGER, ad_soyad TEXT)"
        )
        connection.executemany(
            "INSERT INTO dim_musteri VALUES (?, ?)",
            [(1, "Eski kayıt"), (1, "Çakışan kayıt"), (2, "Müşteri 2")],
        )
        connection.execute(
            "CREATE TABLE dim_hesap (hesap_id INTEGER, musteri_id INTEGER, bakiye REAL)"
        )
        connection.executemany(
            "INSERT INTO dim_hesap VALUES (?, ?, ?)",
            [(10, 1, 100), (10, 2, 200), (11, 2, 300)],
        )

    monkeypatch.setattr(warehouse_builder, "OUTPUT_DB", db_path)

    warehouse_builder.write_warehouse_tables(
        {
            "dim_musteri": (
                pd.DataFrame(
                    [
                        {"musteri_id": 1, "ad_soyad": "Doğru müşteri"},
                        {"musteri_id": 2, "ad_soyad": "Müşteri 2"},
                    ]
                ),
                "musteri_id",
            ),
            "dim_hesap": (
                pd.DataFrame(
                    [
                        {"hesap_id": 10, "musteri_id": 1, "bakiye": 100},
                        {"hesap_id": 11, "musteri_id": 2, "bakiye": 300},
                    ]
                ),
                "hesap_id",
            ),
        },
        replace_tables={"dim_musteri", "dim_hesap"},
    )

    with sqlite3.connect(db_path) as connection:
        customers = connection.execute(
            "SELECT musteri_id, ad_soyad FROM dim_musteri ORDER BY musteri_id"
        ).fetchall()
        accounts = connection.execute(
            "SELECT hesap_id, musteri_id FROM dim_hesap ORDER BY hesap_id"
        ).fetchall()
        indexes = {
            row[1]
            for row in connection.execute("PRAGMA index_list('dim_musteri')").fetchall()
        } | {
            row[1]
            for row in connection.execute("PRAGMA index_list('dim_hesap')").fetchall()
        }

    assert customers == [(1, "Doğru müşteri"), (2, "Müşteri 2")]
    assert accounts == [(10, 1), (11, 2)]
    assert "ux_dim_musteri_musteri_id" in indexes
    assert "ux_dim_hesap_hesap_id" in indexes


def test_existing_warehouse_deduplication_keeps_last_rows_and_clears_assessments(tmp_path):
    db_path = tmp_path / "deduplicate_existing.db"
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            "CREATE TABLE dim_musteri (musteri_id INTEGER, ad_soyad TEXT)"
        )
        connection.executemany(
            "INSERT INTO dim_musteri VALUES (?, ?)",
            [(1, "MySQL müşteri"), (1, "REST müşterisi")],
        )
        connection.execute(
            "CREATE TABLE dim_hesap (hesap_id INTEGER, musteri_id INTEGER)"
        )
        connection.executemany(
            "INSERT INTO dim_hesap VALUES (?, ?)",
            [(10, 1), (10, 2)],
        )
        connection.execute(
            "CREATE TABLE fact_islem (islem_id INTEGER, tutar REAL)"
        )
        connection.executemany(
            "INSERT INTO fact_islem VALUES (?, ?)",
            [(20, 100), (20, 200)],
        )
        connection.execute(
            """
            CREATE TABLE churn_customer_assessments (
                customer_id TEXT PRIMARY KEY,
                assessment_version INTEGER NOT NULL,
                payload TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "INSERT INTO churn_customer_assessments VALUES ('1', 1, '{}')"
        )

    removed = warehouse_builder.deduplicate_existing_warehouse(db_path)

    with sqlite3.connect(db_path) as connection:
        customers = connection.execute(
            "SELECT musteri_id, ad_soyad FROM dim_musteri"
        ).fetchall()
        accounts = connection.execute(
            "SELECT hesap_id, musteri_id FROM dim_hesap"
        ).fetchall()
        transactions = connection.execute(
            "SELECT islem_id, tutar FROM fact_islem"
        ).fetchall()
        assessment_count = connection.execute(
            "SELECT COUNT(*) FROM churn_customer_assessments"
        ).fetchone()[0]
        unique_transaction_index = connection.execute(
            "SELECT 1 FROM pragma_index_list('fact_islem') "
            "WHERE name = 'ux_fact_islem_islem_id'"
        ).fetchone()

    assert removed == {"dim_musteri": 1, "dim_hesap": 1, "fact_islem": 1}
    assert customers == [(1, "REST müşterisi")]
    assert accounts == [(10, 2)]
    assert transactions == [(20, 200)]
    assert assessment_count == 0
    assert unique_transaction_index is not None
    assert list(tmp_path.glob("deduplicate_existing.preclean-*.db"))


def test_anomaly_endpoint_accepts_limit_for_all_high_risk_results(monkeypatch):
    monkeypatch.setattr(
        ml_routes,
        "detect_transaction_anomalies",
        lambda limit: {"sample_size": 800, "anomaly_count": 70, "results": [], "requested_limit": limit},
    )
    client = TestClient(app)

    response = client.get("/api/ml/transactions/anomalies?limit=500")

    assert response.status_code == 200
    assert response.json()["requested_limit"] == 500
    assert client.get("/api/ml/transactions/anomalies?limit=501").status_code == 422


def test_anomaly_input_does_not_multiply_transactions_for_duplicate_accounts(monkeypatch):
    transaction_rows = [
        {
            "islem_id": 1,
            "hesap_id": 10,
            "islem_tarihi": "2026-10-07 12:00:00",
            "tutar": 1000,
            "islem_turu": "transfer",
            "kanal": "mobil",
        }
    ]
    account_rows = [
        {"hesap_id": 10, "musteri_id": 7, "hesap_turu": "Vadesiz", "durum": "Aktif"},
        {"hesap_id": 10, "musteri_id": 8, "hesap_turu": "Vadeli", "durum": "Aktif"},
    ]
    customer_rows = [
        {"musteri_id": 7, "customer_name": "Müşteri 7", "customer_segment": "Retail"},
        {"musteri_id": 8, "customer_name": "Müşteri 8", "customer_segment": "SME"},
    ]

    def fake_fetch_all(sql, parameters=()):
        query = sql.lower()
        if "from fact_islem" in query:
            assert "join" not in query
            return transaction_rows
        if "from dim_hesap" in query:
            return account_rows
        if "from dim_musteri" in query:
            return customer_rows
        return []

    monkeypatch.setattr(anomaly_service, "fetch_all", fake_fetch_all)

    result = anomaly_service._load_numeric_transactions()

    assert len(result) == 1
    assert result[0]["islem_id"] == 1
    assert result[0]["customer_id"] is None
    assert result[0]["customer_name"] is None


def test_midnight_default_timestamp_does_not_count_as_off_hours():
    frequency_counts = Counter()
    midnight_reasons = anomaly_service._rule_reasons(
        {"hesap_id": 10},
        datetime.fromisoformat("2026-10-07 00:00:00"),
        absolute_amount=100,
        amount_threshold=1000,
        frequency_counts=frequency_counts,
        frequency_threshold=5,
    )
    early_morning_reasons = anomaly_service._rule_reasons(
        {"hesap_id": 10},
        datetime.fromisoformat("2026-10-07 02:00:00"),
        absolute_amount=100,
        amount_threshold=1000,
        frequency_counts=frequency_counts,
        frequency_threshold=5,
    )

    assert "İşlem saati olağan dışı zaman aralığında" not in midnight_reasons
    assert "İşlem saati olağan dışı zaman aralığında" in early_morning_reasons


def test_churn_results_include_action_recommendation(monkeypatch):
    customer_rows = [
        {"musteri_id": 1, "account_count": 2, "active_accounts": 2, "total_balance": 90000},
        {"musteri_id": 2, "account_count": 1, "active_accounts": 1, "total_balance": 20000},
    ]
    transaction_rows = [
        {"musteri_id": 1, "islem_tarihi": "2026-04-01", "tutar": 500},
        {"musteri_id": 1, "islem_tarihi": "2026-04-05", "tutar": 700},
        {"musteri_id": 1, "islem_tarihi": "2026-05-10", "tutar": 900},
        {"musteri_id": 1, "islem_tarihi": "2026-06-12", "tutar": 1250},
        {"musteri_id": 1, "islem_tarihi": "2026-07-04", "tutar": 1100},
        {"musteri_id": 1, "islem_tarihi": "2026-07-18", "tutar": 950},
        {"musteri_id": 1, "islem_tarihi": "2026-08-05", "tutar": 1000},
        {"musteri_id": 1, "islem_tarihi": "2026-08-06", "tutar": 1500},
        {"musteri_id": 2, "islem_tarihi": "2026-03-15", "tutar": 1400},
        {"musteri_id": 2, "islem_tarihi": "2026-04-19", "tutar": 1500},
        {"musteri_id": 2, "islem_tarihi": "2026-05-22", "tutar": 1200},
        {"musteri_id": 2, "islem_tarihi": "2026-06-22", "tutar": 1100},
        {"musteri_id": 2, "islem_tarihi": "2026-07-31", "tutar": 900},
        {"musteri_id": 2, "islem_tarihi": "2026-09-15", "tutar": 1200},
        {"musteri_id": 2, "islem_tarihi": "2026-09-16", "tutar": 1100},
        {"musteri_id": 2, "islem_tarihi": "2026-09-18", "tutar": 900},
    ]

    def fake_fetch_all(sql, *args, **kwargs):
        query = sql.lower()
        if "count(distinct h.hesap_id)" in query:
            return customer_rows
        if "from fact_islem t" in query:
            return transaction_rows
        return []

    monkeypatch.setattr(churn_service, "fetch_all", fake_fetch_all)
    monkeypatch.setattr(churn_service, "_load_assessment_snapshot", lambda: None)
    monkeypatch.setattr(churn_service, "_save_assessment_snapshot", lambda customers, metadata: None)

    result = churn_service.score_churn_risk(limit=2)

    assert all(customer["risk_level"] == "High" for customer in result["customers"])
    assert all("recommended_action" in customer for customer in result["customers"])
    assert all(
        customer["recommended_action"] == "Durdur / İncele"
        for customer in result["customers"]
    )


def test_churn_risk_level_uses_requested_percentage_thresholds():
    assert churn_service._risk_level(0.7001) == "High"
    assert churn_service._risk_level(0.70) == "Medium"
    assert churn_service._risk_level(0.50) == "Medium"
    assert churn_service._risk_level(0.4999) == "Low"
    assert churn_service._risk_level(0.20) == "Low"
    assert churn_service._risk_level(0.1999) == "Low"


def test_churn_response_lists_only_customers_above_high_risk_threshold(monkeypatch):
    customers = [
        {"musteri_id": 1, "account_count": 1, "active_accounts": 1, "total_balance": 100},
        {"musteri_id": 2, "account_count": 1, "active_accounts": 1, "total_balance": 100},
        {"musteri_id": 3, "account_count": 1, "active_accounts": 1, "total_balance": 100},
    ]
    transactions = [
        {"musteri_id": 1, "islem_tarihi": "2026-01-01", "tutar": 100},
        {"musteri_id": 2, "islem_tarihi": "2026-04-01", "tutar": 100},
        {"musteri_id": 3, "islem_tarihi": "2026-07-01", "tutar": 100},
        {"musteri_id": 1, "islem_tarihi": "2026-10-01", "tutar": 100},
        {"musteri_id": 2, "islem_tarihi": "2026-10-01", "tutar": 100},
        {"musteri_id": 3, "islem_tarihi": "2026-10-01", "tutar": 100},
        {"musteri_id": 1, "islem_tarihi": "2026-10-02", "tutar": 100},
        {"musteri_id": 2, "islem_tarihi": "2026-10-02", "tutar": 100},
        {"musteri_id": 3, "islem_tarihi": "2026-10-02", "tutar": 100},
        {"musteri_id": 1, "islem_tarihi": "2026-10-03", "tutar": 100},
    ]

    def fake_fetch_all(sql, *args, **kwargs):
        query = sql.lower()
        if "count(distinct h.hesap_id)" in query:
            return customers
        if "from fact_islem t" in query:
            return transactions
        return []

    monkeypatch.setattr(churn_service, "fetch_all", fake_fetch_all)
    monkeypatch.setattr(churn_service, "_load_assessment_snapshot", lambda: None)
    monkeypatch.setattr(churn_service, "_save_assessment_snapshot", lambda customers, metadata: None)

    result = churn_service.score_churn_risk(limit=2000)

    assert all(customer["risk_score"] > 0.7 for customer in result["customers"])
    assert len(result["customers"]) == result["risk_level_counts"]["High"]
