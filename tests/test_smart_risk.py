from fastapi.testclient import TestClient

from backend.main import app
from backend.platform.auth import create_token
from backend.platform.bootstrap import seed_demo_data

client = TestClient(app)


def auth(user: str, role: str) -> dict:
    seed_demo_data()
    return {"Authorization": f"Bearer {create_token(user, role)}"}


def test_routes_require_login():
    for path in ("/api/v1/incidents", "/api/v1/risks", "/api/v1/smart-risk/overview"):
        assert client.get(path).status_code == 401


def test_viewer_is_read_only():
    headers = auth("viewer", "viewer")
    assert client.get("/api/v1/risks", headers=headers).status_code == 200
    assert client.post("/api/v1/risks", headers=headers, json={}).status_code == 403


def test_smart_risk_flow():
    headers = auth("admin", "admin")
    assert client.post("/api/v1/smart-risk/demo", headers=headers).status_code == 200
    data = client.get("/api/v1/smart-risk/overview", headers=headers).json()["data"]
    assert len(data["locations"]) == 5 and data["simulated"] and data["actions"]
    action = data["actions"][0]["id"]
    done = client.patch(f"/api/v1/smart-risk/actions/{action}", headers=headers, json={"status": "منجز"})
    assert done.status_code == 200
    assert client.post("/api/v1/smart-risk/readings", headers=headers, json=[{"x": 1}]).status_code == 422


def test_bad_input_is_not_a_server_error():
    headers = auth("admin", "admin")
    assert client.post("/api/core/detect", headers=headers, json={}).status_code == 503
    report = {"report_type": "safety_summary", "organization_id": "o", "format": "pdf", "title": "t",
              "start_date": "2026-01-01T00:00:00", "end_date": "2026-02-01T00:00:00", "requested_by": "t"}
    assert client.post("/api/reports/generate", headers=headers, json=report).status_code == 200
    assert client.post("/api/predictive/twins/missing/simulate?scenario_name=a", headers=headers, json={}).status_code == 404
