from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "ia-pro-backend",
        "version": "1.0.26",
    }


def test_root():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["name"] == "IA Pro"
