from ml.retail import service


def test_outlier_model_samples_the_full_warehouse_period(monkeypatch, tmp_path):
    warehouse_path = tmp_path / "warehouse.db"
    warehouse_path.write_bytes(b"test revision")
    monkeypatch.setattr(service.warehouse, "WAREHOUSE_PATH", warehouse_path)
    queries = []
    rows = [
        {
            "line_id": line_id,
            "invoice_no": f"I{line_id}",
            "invoice_date": "2011-01-01",
            "customer_id": "1",
            "product_id": "P1",
            "description": "Product",
            "quantity": float(line_id % 7 + 1),
            "unit_price_gbp": float(line_id % 11 + 1),
            "line_total_gbp": float((line_id % 7 + 1) * (line_id % 11 + 1)),
        }
        for line_id in range(1, 61)
    ]

    def fake_fetch_all(query, parameters=()):
        queries.append((query, parameters))
        if "COUNT(*) AS row_count" in query:
            return [{"row_count": len(rows)}]
        return rows

    service._detect_sales_outliers_cached.cache_clear()
    monkeypatch.setattr(service, "fetch_all", fake_fetch_all)

    report = service.detect_sales_outliers(limit=3)

    assert report["sample_size"] == 60
    assert report["sample_scope"] == "Tüm gözlem dönemine yayılan deterministik örnek"
    assert report["review_rate"] == service.ANOMALY_REVIEW_RATE
    assert "s.line_id % ? = 0" in queries[1][0]
    assert "ORDER BY s.line_id DESC" not in queries[1][0]
    assert queries[1][1] == (1, service.ANOMALY_SAMPLE_LIMIT)
    assert len(report["results"]) <= 3
    service._detect_sales_outliers_cached.cache_clear()
