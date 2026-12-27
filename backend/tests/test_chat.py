from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)

TEST_CONVERSATION_ID = "11111111-1111-4111-8111-111111111111"


@pytest.fixture(autouse=True)
def mock_supabase_rest():
    async def fake_insert(table, access_token, data):
        if table == "conversations":
            return [{"id": TEST_CONVERSATION_ID}]
        return []

    with (
        patch(
            "app.main.supabase.insert",
            new_callable=AsyncMock,
            side_effect=fake_insert,
        ),
        patch(
            "app.main.supabase.select",
            new_callable=AsyncMock,
            return_value=[],
        ),
        patch(
            "app.main.supabase.update",
            new_callable=AsyncMock,
            return_value=[],
        ),
    ):
        yield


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
    assert data["conversation_id"] == TEST_CONVERSATION_ID

    mock_generate.assert_awaited_once_with(
        "Bonjour IA Pro",
        history=[],
    )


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

def test_list_conversations_returns_user_conversations():
    with patch(
        "app.main.supabase.select",
        new_callable=AsyncMock,
        return_value=[
            {
                "id": TEST_CONVERSATION_ID,
                "title": "Ma conversation",
                "created_at": "2026-12-27T10:00:00Z",
                "updated_at": "2026-12-27T11:00:00Z",
            }
        ],
    ) as mock_select:
        response = client.get("/conversations")

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert len(response.json()["conversations"]) == 1

    params = mock_select.await_args.args[2]
    assert params["user_id"] == "eq.test-user-id"


def test_list_conversations_rejects_invalid_pagination():
    response = client.get("/conversations?limit=101")

    assert response.status_code == 422


def test_get_conversation_messages_checks_ownership():
    with patch(
        "app.main.supabase.select",
        new_callable=AsyncMock,
        return_value=[],
    ) as mock_select:
        response = client.get(
            f"/conversations/{TEST_CONVERSATION_ID}/messages"
        )

    assert response.status_code == 404
    assert mock_select.await_count == 1

    params = mock_select.await_args.args[2]
    assert params["user_id"] == "eq.test-user-id"


def test_get_conversation_messages_returns_history():
    async def fake_select(table, access_token, params):
        if table == "conversations":
            return [{"id": TEST_CONVERSATION_ID}]

        return [
            {
                "id": "22222222-2222-4222-8222-222222222222",
                "conversation_id": TEST_CONVERSATION_ID,
                "role": "user",
                "content": "Bonjour",
                "created_at": "2026-12-27T10:00:00Z",
            }
        ]

    with patch(
        "app.main.supabase.select",
        new_callable=AsyncMock,
        side_effect=fake_select,
    ) as mock_select:
        response = client.get(
            f"/conversations/{TEST_CONVERSATION_ID}/messages"
        )

    assert response.status_code == 200
    data = response.json()

    assert data["success"] is True
    assert len(data["messages"]) == 1
    assert data["messages"][0]["content"] == "Bonjour"
    assert mock_select.await_count == 2


def test_get_conversation_messages_rejects_invalid_pagination():
    response = client.get(
        f"/conversations/{TEST_CONVERSATION_ID}/messages?offset=-1"
    )

    assert response.status_code == 422
