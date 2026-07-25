from fastapi.testclient import TestClient

from attest.api.main import app


def test_healthz() -> None:
    r = TestClient(app).get("/healthz")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["event_schema_version"] == "1"


def test_close_status_stub_typed() -> None:
    r = TestClient(app).get("/v1/close/status")
    assert r.status_code == 200
    assert r.json()["signed_off"] is False
