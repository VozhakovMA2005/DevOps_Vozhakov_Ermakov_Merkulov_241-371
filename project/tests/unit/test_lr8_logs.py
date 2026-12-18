from __future__ import annotations

import json
import logging
import re

from fastapi.testclient import TestClient

from app.main import create_app


def test_sensitive_http_inputs_and_exception_stay_out_of_logs(monkeypatch, capsys):
    canary = "SYNTHETIC-LR8-MARKER"
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://example@localhost/audfond")
    monkeypatch.setenv("JWT_SECRET", "x" * 48)
    monkeypatch.setenv("LOG_FORMAT", "json")
    monkeypatch.setenv("LOG_LEVEL", "INFO")
    root = logging.getLogger()
    saved_handlers, saved_level = root.handlers[:], root.level
    try:
        app = create_app()

        @app.post("/test/{name}")
        def fail(name: str):
            raise RuntimeError(canary + name)

        client = TestClient(app)
        missing = client.get(f"/missing/{canary}")
        assert missing.status_code == 404
        failure = client.post(
            f"/test/{canary}?query={canary}",
            json={"password": canary},
            headers={
                "Authorization": "Bearer " + canary,
                "Cookie": "session=" + canary,
                "X-Request-Id": canary,
            },
        )
        assert failure.status_code == 500
        request_id = failure.headers["X-Request-Id"]
        assert re.fullmatch(r"[0-9a-f]{32}", request_id)
        assert failure.json()["request_id"] == request_id
        output = capsys.readouterr().out
        assert canary not in output
        events = [json.loads(line) for line in output.splitlines()]
        assert any(item["event"] == "request_failed" for item in events)
        access = next(item for item in events if item.get("status") == 500)
        assert {
            "ts",
            "level",
            "event",
            "path",
            "status",
            "result",
            "request_id",
        } <= access.keys()
        assert access["path"] == "/test/{name}"
        assert access["request_id"] == request_id
    finally:
        root.handlers = saved_handlers
        root.setLevel(saved_level)
