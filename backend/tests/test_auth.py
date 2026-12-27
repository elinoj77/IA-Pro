from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from app.main import app
from app.core.auth import get_current_user
from app.core.config import settings


client = TestClient(app)

TEST_CONVERSATION_ID = str(uuid4())


def prepare_auth_test(monkeypatch):
    app.dependency_overrides.pop(get_current_user, None)

    monkeypatch.setattr(
        settings,
        "SUPABASE_URL",
        "https://example.supabase.co",
    )
    monkeypatch.setattr(
        settings,
        "SUPABASE_PUBLISHABLE_KEY",
        "sb_publishable_test",
    )


class FakeResponse:
    def __init__(self, status_code, data=None):
        self.status_code = status_code
        self.data = data or {}
        self.content = b"{}" if status_code != 204 else b""

    def json(self):
        return self.data


class FakeAsyncClient:
    def __init__(self, response):
        self.response = response

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def get(self, url, headers=None):
        assert url == "https://example.supabase.co/auth/v1/user"
        assert headers["apikey"] == "sb_publishable_test"
        assert headers["Authorization"] == "Bearer test-token"
        return self.response


class FakeRESTClient:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def request(
        self,
        method,
        url,
        headers=None,
        params=None,
        json=None,
    ):
        assert headers["apikey"] == "sb_publishable_test"
        assert headers["Authorization"] == "Bearer test-token"

        if method == "POST" and url.endswith("/conversations"):
            return FakeResponse(
                201,
                [{"id": TEST_CONVERSATION_ID}],
            )

        if method == "GET" and url.endswith("/messages"):
            return FakeResponse(200, [])

        return FakeResponse(200, [])


class FailingAsyncClient:
    def __init__(self, error):
        self.error = error

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def get(self, url, headers=None):
        raise self.error


def test_protected_route_rejects_missing_token(monkeypatch):
    prepare_auth_test(monkeypatch)

    response = client.post(
        "/chat",
        json={"message": "Bonjour"},
    )

    assert response.status_code == 401


def test_valid_supabase_token_allows_access(monkeypatch):
    prepare_auth_test(monkeypatch)

    user = {
        "id": "test-user-id",
        "email": "test@iapro.local",
    }
    fake_response = FakeResponse(200, user)
    conversation_id = "11111111-1111-4111-8111-111111111111"

    async def fake_insert(table, access_token, data):
        if table == "conversations":
            return [{"id": conversation_id}]
        return []

    with (
        patch(
            "app.core.auth.httpx.AsyncClient",
            return_value=FakeAsyncClient(fake_response),
        ),
        patch(
            "app.main.supabase.insert",
            new_callable=AsyncMock,
            side_effect=fake_insert,
        ) as mock_insert,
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
        patch(
            "app.main.engine_manager.generate",
            new_callable=AsyncMock,
            return_value="Bonjour depuis IA Pro.",
        ) as mock_generate,
    ):
        response = client.post(
            "/chat",
            headers={"Authorization": "Bearer test-token"},
            json={"message": "Bonjour"},
        )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["conversation_id"] == conversation_id

    mock_generate.assert_awaited_once_with(
        "Bonjour",
        history=[],
    )
    assert mock_insert.await_count == 3


def test_invalid_supabase_token_returns_401(monkeypatch):
    prepare_auth_test(monkeypatch)

    fake_response = FakeResponse(401)

    with patch(
        "app.core.auth.httpx.AsyncClient",
        return_value=FakeAsyncClient(fake_response),
    ):
        response = client.post(
            "/chat",
            headers={"Authorization": "Bearer test-token"},
            json={"message": "Bonjour"},
        )

    assert response.status_code == 401


def test_supabase_unavailable_returns_503(monkeypatch):
    prepare_auth_test(monkeypatch)

    fake_response = FakeResponse(500)

    with patch(
        "app.core.auth.httpx.AsyncClient",
        return_value=FakeAsyncClient(fake_response),
    ):
        response = client.post(
            "/chat",
            headers={"Authorization": "Bearer test-token"},
            json={"message": "Bonjour"},
        )

    assert response.status_code == 503


def test_supabase_timeout_returns_503(monkeypatch):
    prepare_auth_test(monkeypatch)

    with patch(
        "app.core.auth.httpx.AsyncClient",
        return_value=FailingAsyncClient(
            httpx.TimeoutException("Timeout de test")
        ),
    ):
        response = client.post(
            "/chat",
            headers={"Authorization": "Bearer test-token"},
            json={"message": "Bonjour"},
        )

    assert response.status_code == 503
    assert "ne répond pas" in response.json()["detail"]


def test_supabase_network_error_returns_503(monkeypatch):
    prepare_auth_test(monkeypatch)

    with patch(
        "app.core.auth.httpx.AsyncClient",
        return_value=FailingAsyncClient(
            httpx.ConnectError("Erreur réseau de test")
        ),
    ):
        response = client.post(
            "/chat",
            headers={"Authorization": "Bearer test-token"},
            json={"message": "Bonjour"},
        )

    assert response.status_code == 503
    assert "contacter" in response.json()["detail"]


def test_missing_supabase_configuration_returns_503(monkeypatch):
    prepare_auth_test(monkeypatch)

    monkeypatch.setattr(settings, "SUPABASE_URL", "")

    response = client.post(
        "/chat",
        headers={"Authorization": "Bearer test-token"},
        json={"message": "Bonjour"},
    )

    assert response.status_code == 503


def test_invalid_supabase_user_data_returns_503(monkeypatch):
    prepare_auth_test(monkeypatch)

    fake_response = FakeResponse(
        200,
        {"email": "test@iapro.local"},
    )

    with patch(
        "app.core.auth.httpx.AsyncClient",
        return_value=FakeAsyncClient(fake_response),
    ):
        response = client.post(
            "/chat",
            headers={"Authorization": "Bearer test-token"},
            json={"message": "Bonjour"},
        )

    assert response.status_code == 503
    assert "invalide" in response.json()["detail"]
