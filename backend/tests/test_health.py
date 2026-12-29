from fastapi.testclient import TestClient

from app.main import app


def test_health_reports_paper_and_live_disabled():
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["trading_mode"] == "PAPER"
    assert payload["live_trading_enabled"] is False


def test_readiness_does_not_claim_system_ready():
    response = TestClient(app).get("/api/system/readiness")
    assert response.status_code == 200
    assert response.json()["ready"] is False
