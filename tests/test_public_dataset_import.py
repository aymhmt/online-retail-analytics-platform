import sqlite3

import pandas as pd
import pytest

from scripts.import_online_retail_benchmark import (
    DATASET_LICENSE,
    _write_database,
    prepare_dataset,
)


def _source_rows():
    return pd.DataFrame(
        [
            {
                "InvoiceNo": "536365",
                "StockCode": "85123A",
                "Description": "Product",
                "Quantity": 2,
                "InvoiceDate": "2010-12-01 08:26:00",
                "UnitPrice": 3.5,
                "CustomerID": 17850.0,
                "Country": "United Kingdom",
            },
            {
                "InvoiceNo": "C536366",
                "StockCode": 21730,
                "Description": "Returned",
                "Quantity": -1,
                "InvoiceDate": "2010-12-01 08:28:00",
                "UnitPrice": 4.0,
                "CustomerID": None,
                "Country": "United Kingdom",
            },
        ]
    )


def test_prepare_dataset_preserves_returns_and_does_not_invent_customers():
    transactions, customers = prepare_dataset(_source_rows())

    assert transactions["line_id"].tolist() == [1, 2]
    assert transactions["customer_id"].iloc[0] == "17850"
    assert pd.isna(transactions["customer_id"].iloc[1])
    assert transactions["line_total_gbp"].tolist() == [7.0, -4.0]
    assert transactions["is_cancellation"].tolist() == [0, 1]
    assert customers.to_dict(orient="records") == [
        {"customer_id": "17850", "country": "United Kingdom"}
    ]


def test_prepare_dataset_rejects_unexpected_schema():
    with pytest.raises(ValueError, match="sütunlar eksik"):
        prepare_dataset(pd.DataFrame({"InvoiceNo": ["536365"]}))


def test_prepare_dataset_rejects_non_finite_values_and_preserves_adjustments():
    non_finite = _source_rows()
    non_finite.loc[0, "UnitPrice"] = float("inf")
    with pytest.raises(ValueError, match="sonlu olmayan"):
        prepare_dataset(non_finite)

    overflow = _source_rows()
    overflow["Quantity"] = overflow["Quantity"].astype(float)
    overflow["UnitPrice"] = overflow["UnitPrice"].astype(float)
    overflow.loc[0, "Quantity"] = 1e308
    overflow.loc[0, "UnitPrice"] = 1e308
    with pytest.raises(ValueError, match="hesaplamasında sonlu olmayan"):
        prepare_dataset(overflow)

    adjustment = _source_rows()
    adjustment.loc[0, "UnitPrice"] = -1
    transactions, _ = prepare_dataset(adjustment)
    assert transactions["unit_price_gbp"].iloc[0] == -1
    assert transactions["line_total_gbp"].iloc[0] == -2


def test_benchmark_database_is_isolated_and_records_attribution(tmp_path):
    transactions, customers = prepare_dataset(_source_rows())
    archive_path = tmp_path / "source.zip"
    archive_path.write_bytes(b"test archive bytes")
    database_path = tmp_path / "benchmark.db"

    _write_database(transactions, customers, archive_path, database_path)

    with sqlite3.connect(database_path) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        metadata = connection.execute(
            "SELECT license, transaction_line_count, customer_count "
            "FROM dataset_metadata"
        ).fetchone()
        amounts = connection.execute(
            "SELECT line_total_gbp FROM fact_sales_line ORDER BY line_id"
        ).fetchall()
        foreign_key_errors = connection.execute("PRAGMA foreign_key_check").fetchall()

    assert tables == {
        "dim_customer",
        "dim_product",
        "dim_invoice",
        "fact_sales_line",
        "dataset_metadata",
    }
    assert metadata == (DATASET_LICENSE, 2, 1)
    assert amounts == [(7.0,), (-4.0,)]
    assert foreign_key_errors == []


def test_retail_kpis_exclude_cancellations_but_net_returns(tmp_path, monkeypatch):
    from api.services import warehouse
    from api.services.retail_analytics import get_monthly_sales, get_retail_kpis

    source = pd.concat(
        [
            _source_rows(),
            pd.DataFrame(
                [
                    {
                        "InvoiceNo": "536367",
                        "StockCode": "85123A",
                        "Description": "Product",
                        "Quantity": -1,
                        "InvoiceDate": "2010-12-01 09:00:00",
                        "UnitPrice": 2.0,
                        "CustomerID": 17850.0,
                        "Country": "United Kingdom",
                    }
                ]
            ),
        ],
        ignore_index=True,
    )
    transactions, customers = prepare_dataset(source)
    archive_path = tmp_path / "source.zip"
    archive_path.write_bytes(b"test archive bytes")
    database_path = tmp_path / "benchmark.db"
    _write_database(transactions, customers, archive_path, database_path)
    monkeypatch.setattr(warehouse, "WAREHOUSE_PATH", database_path)

    kpis = get_retail_kpis()
    monthly = get_monthly_sales()

    assert kpis["order_count"] == 2
    assert kpis["gross_sales_gbp"] == 7.0
    assert kpis["net_sales_gbp"] == 5.0
    assert kpis["warehouse_loaded_at_utc"]
    assert monthly[0]["net_sales_gbp"] == 5.0
