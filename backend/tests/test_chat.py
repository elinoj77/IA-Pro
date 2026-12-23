from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_chat_receives_message():
    response = client.post(
        "/chat",
        json={"message": "Bonjour IA Pro"},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["success"] is True
    assert data["received_message"] == "Bonjour IA Pro"
    assert "bien été reçu" in data["reply"]


def test_chat_rejects_empty_message():
    response = client.post(
        "/chat",
        json={"message": "   "},
    )

    assert response.status_code == 422


def test_chat_rejects_missing_message():
    response = client.post("/chat", json={})

    assert response.status_code == 422
