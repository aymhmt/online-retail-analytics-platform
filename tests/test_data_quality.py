import sqlite3

import pandas as pd

from api.services.data_quality import build_data_quality_report
from scripts.data_cleaning import clean_records


def _warehouse_with_quality_rows() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.executescript(
        """
        CREATE TABLE dim_musteri (
            musteri_id INTEGER, ad_soyad TEXT, eposta TEXT, telefon TEXT,
            sehir TEXT, segment TEXT, kayit_tarihi TEXT,
            review_note TEXT, reviewed_by TEXT, reviewed_at TEXT
        );
        CREATE TABLE dim_hesap (
            hesap_id INTEGER, musteri_id INTEGER, hesap_turu TEXT,
            bakiye REAL, acilis_tarihi TEXT, durum TEXT
        );
        CREATE TABLE dim_departman (departman_id INTEGER, departman_adi TEXT);
        CREATE TABLE fact_islem (
            islem_id INTEGER, hesap_id INTEGER, islem_tarihi TEXT,
            tutar REAL, islem_turu TEXT, kanal TEXT, aciklama TEXT,
            review_note TEXT, reviewed_by TEXT, reviewed_at TEXT
        );
        CREATE TABLE fact_gider (
            gider_id INTEGER, departman_id INTEGER, tarih TEXT, kategori TEXT,
            tutar REAL, aciklama TEXT, onaylayan TEXT,
            tutar_gecerli_mi INTEGER, tarih_gecerli_mi INTEGER
        );
        INSERT INTO dim_musteri VALUES
            (1, 'Test Müşteri', 'test@example.com', '+905551234567',
             'Ankara', 'Bireysel', '2020-01-01', NULL, NULL, NULL);
        INSERT INTO dim_hesap VALUES
            (1, 1, 'Vadesiz Mevduat', 100.0, '2020-01-01', 'Aktif');
        INSERT INTO dim_departman VALUES (1, 'Operasyon');
        INSERT INTO fact_gider VALUES
            (1, 1, '2025-01-01', 'Ofis', 100.0, 'Gider', 'Onaylayan', 1, 1);
        """
    )
    connection.executemany(
        """
        INSERT INTO fact_islem
            (islem_id, hesap_id, islem_tarihi, tutar, islem_turu, kanal,
             aciklama, review_note, reviewed_by, reviewed_at)
        VALUES (?, 1, '2025-01-01', ?, 'EFT', 'ATM', 'İşlem', NULL, NULL, NULL)
        """,
        [(transaction_id, amount) for transaction_id, amount in enumerate((*range(10, 18), 10000), 1)],
    )
    return connection


def test_optional_risk_review_fields_and_outliers_do_not_reduce_quality_score():
    connection = _warehouse_with_quality_rows()
    try:
        report = build_data_quality_report(connection)
    finally:
        connection.close()

    customer = next(table for table in report["tables"] if table["table"] == "dim_musteri")
    transactions = next(table for table in report["tables"] if table["table"] == "fact_islem")

    assert customer["missing_values"] == 0
    assert customer["invalid_records"] == 0
    assert transactions["quality_score"] == 100.0
    assert transactions["invalid_records"] == 0
    assert transactions["validation_errors"] == 0
    assert transactions["outliers"] == 1
    assert transactions["issue_breakdown"] == {"statistical_outlier": 1}


def test_missing_business_field_still_marks_record_invalid():
    connection = _warehouse_with_quality_rows()
    try:
        connection.execute("UPDATE fact_islem SET aciklama = NULL WHERE islem_id = 1")
        report = build_data_quality_report(connection)
    finally:
        connection.close()

    transactions = next(table for table in report["tables"] if table["table"] == "fact_islem")
    assert transactions["invalid_records"] == 1
    assert transactions["missing_values"] == 1


def test_source_category_variants_are_normalized_to_warehouse_values():
    accounts = clean_records(
        "accounts",
        pd.DataFrame(
            [
                {
                    "account_id": 1,
                    "customer_id": 1,
                    "account_type": "Yatirim Hesabi",
                    "balance": 100,
                    "opened_date": "2020-01-01",
                    "status": "Aktif",
                },
                {
                    "account_id": 2,
                    "customer_id": 1,
                    "account_type": "Emeklilik Hesabi",
                    "balance": 100,
                    "opened_date": "2020-01-01",
                    "status": "Aktif",
                },
            ]
        ),
        primary_key="account_id",
        references={"customer_id": {1}},
    )
    transactions = clean_records(
        "transactions",
        pd.DataFrame(
            [
                {
                    "transaction_id": index,
                    "account_id": 1,
                    "tx_date": "2025-01-01",
                    "amount": 100,
                    "tx_type": transaction_type,
                    "channel": channel,
                    "description": "Test",
                }
                for index, (transaction_type, channel) in enumerate(
                    (
                        ("Para Yatirma", "Internet Subesi"),
                        ("Para Cekme", "Sube"),
                        ("Kartli Odeme", "Cagri Merkezi"),
                        ("Fatura Odeme", "ATM"),
                        ("Yatirim Alimi", "Mobil Uygulama"),
                    ),
                    1,
                )
            ]
        ),
        primary_key="transaction_id",
        references={"account_id": {1}},
    )

    assert accounts.frame["account_type"].tolist() == ["Yatırım Hesabı", "Emeklilik Hesabı"]
    assert transactions.frame["tx_type"].tolist() == [
        "Para Yatırma",
        "Para Çekme",
        "Kartlı Ödeme",
        "Fatura Ödeme",
        "Yatırım Alımı",
    ]
    assert transactions.frame["channel"].tolist() == [
        "İnternet Şubesi",
        "Şube",
        "Çağrı Merkezi",
        "ATM",
        "Mobil Uygulama",
    ]
