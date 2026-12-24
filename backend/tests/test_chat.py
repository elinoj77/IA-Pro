from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_chat_receives_message():
    with patch(
        "app.main.engine_manager.generate",
        new_callable=AsyncMock,
    ) as mock_generate:

        mock_generate.return_value = "Bonjour ! Je suis IA Pro."

        response = client.post(
            "/chat",
            json={"message": "Bonjour IA Pro"},
        )

    assert response.status_code == 200

    data = response.json()

    assert data["success"] is True
    assert data["received_message"] == "Bonjour IA Pro"
    assert data["reply"] == "Bonjour ! Je suis IA Pro."

    mock_generate.assert_awaited_once_with("Bonjour IA Pro")


def test_chat_rejects_empty_message():
    response = client.post(
        "/chat",
        json={"message": "   "},
    )

    assert response.status_code == 422


def test_chat_rejects_missing_message():
    response = client.post(
        "/chat",
        json={},
    )

    assert response.status_code == 422

def test_chat_returns_503_without_groq_api_key():
    with patch(
        "app.engines.conversation.settings.GROQ_API_KEY",
        "",
    ):
        response = client.post(
            "/chat",
            json={"message": "Bonjour IA Pro"},
        )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "La clé API Groq n'est pas configurée sur le serveur."
    )
