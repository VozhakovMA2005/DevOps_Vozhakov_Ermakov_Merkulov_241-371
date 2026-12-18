from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app import metrics


def test_prometheus_samples_and_unavailable_db(monkeypatch):
    app = FastAPI()
    telemetry = metrics.ApplicationMetrics(app)
    telemetry.observe("GET", "/healthz", 200, 0.01)
    telemetry.observe("GET", "/readyz", 503, 0.02)
    client = TestClient(app)
    monkeypatch.setattr(metrics, "usable_room_count", lambda: 12)
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "audfond_application_up 1.0" in response.text
    assert "audfond_database_ready 1.0" in response.text
    assert "audfond_rooms_usable 12.0" in response.text
    assert (
        'audfond_http_requests_total{method="GET",route="/readyz",status="503"} 1.0'
        in response.text
    )
    assert "audfond_http_request_duration_seconds_bucket" in response.text

    def unavailable():
        raise SQLAlchemyError("synthetic diagnostic")

    monkeypatch.setattr(metrics, "usable_room_count", unavailable)
    output = client.get("/metrics").text
    assert "audfond_database_ready 0.0" in output
    assert "audfond_rooms_usable " not in output
