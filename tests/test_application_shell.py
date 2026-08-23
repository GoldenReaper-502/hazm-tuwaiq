"""اختبارات عقد تشغيل واجهة حزم طويق الموحدة."""

from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_root_serves_the_application_shell():
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "حزم طويق" in response.text
    assert "/static/app.js" in response.text


def test_static_frontend_assets_are_available():
    response = client.get("/static/app.js")

    assert response.status_code == 200
    assert "const API_BASE_URL" in response.text
    assert "const I18N" not in response.text


def test_v1_health_contract_is_available():
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
