from ml.retail import service


def test_forecast_excludes_last_incomplete_month(monkeypatch):
    monthly_rows = [
        {"month": f"2011-{month:02d}", "value": month * 100}
        for month in range(1, 8)
    ]

    def fake_fetch_all(query, parameters=()):
        if "MAX(date(invoice_date))" in query:
            return [{"last_date": "2011-07-15"}]
        return monthly_rows

    monkeypatch.setattr(service, "fetch_all", fake_fetch_all)

    report = service.forecast_sales(horizon=1)

    assert report["training_months"] == 6
    assert report["actuals"][-1]["month"] == "2011-06"
    assert report["forecast"][0]["month"] == "2011-07"


def test_forecast_cache_is_invalidated_when_warehouse_changes(monkeypatch, tmp_path):
    warehouse_path = tmp_path / "warehouse.db"
    warehouse_path.write_bytes(b"first revision")
    monkeypatch.setattr(service.warehouse, "WAREHOUSE_PATH", warehouse_path)
    monthly_rows = [
        {"month": f"2011-{month:02d}", "value": month * 100}
        for month in range(1, 8)
    ]
    calls = []

    def fake_fetch_all(query, parameters=()):
        calls.append(query)
        if "MAX(date(invoice_date))" in query:
            return [{"last_date": "2011-07-31"}]
        return monthly_rows

    service._forecast_sales_cached.cache_clear()
    monkeypatch.setattr(service, "fetch_all", fake_fetch_all)

    service.forecast_sales(horizon=1)
    service.forecast_sales(horizon=1)
    assert len(calls) == 2

    warehouse_path.write_bytes(b"second revision")
    service.forecast_sales(horizon=1)
    assert len(calls) == 4
    service._forecast_sales_cached.cache_clear()
