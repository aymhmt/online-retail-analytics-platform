from fastapi.testclient import TestClient

from api.main import app
from api.services import platform_logs


def test_app_no_longer_requires_or_exposes_login(monkeypatch, tmp_path):
    monkeypatch.setattr(platform_logs, "PLATFORM_LOGS_PATH", tmp_path / "logs.db")

    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        dashboard = client.get("/")
        assert dashboard.status_code == 200
        assert "Satış &amp; İadeler" in dashboard.text
        assert "Müşteri Segmentleri" in dashboard.text
        assert "İstek Kayıtları" not in dashboard.text
        assert "Veri Analisti" not in dashboard.text
        assert client.get("/login").status_code == 404
        assert client.post(
            "/api/auth/login",
            json={"username": "demo", "password": "demo"},
        ).status_code == 404
