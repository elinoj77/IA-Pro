import httpx
import pytest

from unittest.mock import patch

from app.core.config import settings
from app.core.supabase import SupabaseError, SupabaseREST


class FakeResponse:
    def __init__(self, status_code=200, data=None):
        self.status_code = status_code
        self.data = data if data is not None else []
        self.content = b"[]" if data is None else b'{"id":"test-id"}'

    def json(self):
        return self.data


class FakeAsyncClient:
    def __init__(self, response=None, error=None):
        self.response = response or FakeResponse()
        self.error = error
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))

        if self.error:
            raise self.error

        return self.response


@pytest.fixture
def supabase_settings(monkeypatch):
    monkeypatch.setattr(
        settings, "SUPABASE_URL", "https://example.supabase.co"
    )
    monkeypatch.setattr(
        settings, "SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test"
    )


@pytest.mark.asyncio
async def test_select_uses_user_session(supabase_settings):
    client = FakeAsyncClient(
        FakeResponse(200, [{"id": "conversation-1"}])
    )

    with patch(
        "app.core.supabase.httpx.AsyncClient",
        return_value=client,
    ):
        result = await SupabaseREST().select(
            "conversations",
            "user-access-token",
            {"select": "id", "limit": "10"},
        )

    assert result == [{"id": "conversation-1"}]

    method, url, kwargs = client.calls[0]
    assert method == "GET"
    assert url == "https://example.supabase.co/rest/v1/conversations"
    assert kwargs["headers"]["apikey"] == "sb_publishable_test"
    assert kwargs["headers"]["Authorization"] == "Bearer user-access-token"
    assert kwargs["params"]["limit"] == "10"


@pytest.mark.asyncio
async def test_insert_requests_returned_record(supabase_settings):
    client = FakeAsyncClient(
        FakeResponse(201, [{"id": "message-1"}])
    )

    with patch(
        "app.core.supabase.httpx.AsyncClient",
        return_value=client,
    ):
        result = await SupabaseREST().insert(
            "messages",
            "user-access-token",
            {"content": "Bonjour", "role": "user"},
        )

    assert result == [{"id": "message-1"}]
    assert client.calls[0][0] == "POST"
    assert client.calls[0][2]["headers"]["Prefer"] == "return=representation"


@pytest.mark.asyncio
async def test_update_requests_returned_record(supabase_settings):
    client = FakeAsyncClient(
        FakeResponse(200, [{"id": "conversation-1"}])
    )

    with patch(
        "app.core.supabase.httpx.AsyncClient",
        return_value=client,
    ):
        result = await SupabaseREST().update(
            "conversations",
            "user-access-token",
            {"id": "eq.conversation-1"},
            {"title": "Nouvelle conversation"},
        )

    assert result == [{"id": "conversation-1"}]
    assert client.calls[0][0] == "PATCH"
    assert client.calls[0][2]["params"]["id"] == "eq.conversation-1"


@pytest.mark.asyncio
async def test_forbidden_table_is_rejected_before_network():
    with pytest.raises(SupabaseError, match="Table Supabase non autorisée"):
        await SupabaseREST().select(
            "users",
            "user-access-token",
            {"select": "*"},
        )


@pytest.mark.asyncio
async def test_http_401_is_converted_to_supabase_error(supabase_settings):
    client = FakeAsyncClient(FakeResponse(401))

    with patch(
        "app.core.supabase.httpx.AsyncClient",
        return_value=client,
    ):
        with pytest.raises(SupabaseError) as error:
            await SupabaseREST().select(
                "messages",
                "invalid-token",
                {"select": "*"},
            )

    assert error.value.status_code == 401
    assert str(error.value) == "Accès Supabase refusé."


@pytest.mark.asyncio
async def test_network_timeout_is_handled(supabase_settings):
    client = FakeAsyncClient(
        error=httpx.TimeoutException("timeout")
    )

    with patch(
        "app.core.supabase.httpx.AsyncClient",
        return_value=client,
    ):
        with pytest.raises(
            SupabaseError,
            match="Le service Supabase ne répond pas",
        ):
            await SupabaseREST().select(
                "conversations",
                "user-access-token",
                {"select": "*"},
            )


@pytest.mark.asyncio
async def test_empty_user_token_is_rejected():
    with pytest.raises(SupabaseError, match="Session utilisateur invalide"):
        await SupabaseREST().select(
            "messages",
            "",
            {"select": "*"},
        )


@pytest.mark.asyncio
async def test_rpc_uses_user_session_and_authorized_operation(supabase_settings):
    client = FakeAsyncClient(
        FakeResponse(
            200,
            [{
                "allowed": True,
                "retry_after_seconds": 0,
                "remaining": 2,
                "limit": 3,
            }],
        )
    )

    with patch(
        "app.core.supabase.httpx.AsyncClient",
        return_value=client,
    ):
        result = await SupabaseREST().call_rpc(
            "reserve_ai_request",
            "user-access-token",
            operation="vision",
        )

    assert result["allowed"] is True
    assert result["retry_after_seconds"] == 0

    method, url, kwargs = client.calls[0]
    assert method == "POST"
    assert url == (
        "https://example.supabase.co/rest/v1/rpc/reserve_ai_request"
    )
    assert kwargs["headers"]["apikey"] == "sb_publishable_test"
    assert kwargs["headers"]["Authorization"] == "Bearer user-access-token"
    assert kwargs["json"] == {"p_operation": "vision"}


@pytest.mark.asyncio
async def test_rpc_accepts_image_generation(supabase_settings):
    client = FakeAsyncClient(
        FakeResponse(
            200,
            [{
                "allowed": True,
                "retry_after_seconds": 0,
                "remaining": 2,
                "limit": 3,
            }],
        )
    )

    with patch(
        "app.core.supabase.httpx.AsyncClient",
        return_value=client,
    ):
        await SupabaseREST().call_rpc(
            "reserve_ai_request",
            "user-access-token",
            operation="image_generation",
        )

    assert client.calls[0][2]["json"] == {
        "p_operation": "image_generation"
    }


@pytest.mark.asyncio
async def test_rpc_rejects_unknown_function_before_network():
    with pytest.raises(SupabaseError, match="Fonction RPC Supabase non autorisée"):
        await SupabaseREST().call_rpc(
            "unknown_function",
            "user-access-token",
            operation="vision",
        )


@pytest.mark.asyncio
async def test_rpc_rejects_unknown_operation_before_network():
    with pytest.raises(SupabaseError, match="Opération IA non autorisée"):
        await SupabaseREST().call_rpc(
            "reserve_ai_request",
            "user-access-token",
            operation="chat",
        )


@pytest.mark.asyncio
async def test_rpc_rejects_invalid_response(supabase_settings):
    client = FakeAsyncClient(FakeResponse(200, [{"allowed": "yes"}]))

    with patch(
        "app.core.supabase.httpx.AsyncClient",
        return_value=client,
    ):
        with pytest.raises(SupabaseError, match="Décision RPC Supabase invalide"):
            await SupabaseREST().call_rpc(
                "reserve_ai_request",
                "user-access-token",
                operation="vision",
            )


@pytest.mark.asyncio
async def test_rpc_handles_http_403(supabase_settings):
    client = FakeAsyncClient(FakeResponse(403))

    with patch(
        "app.core.supabase.httpx.AsyncClient",
        return_value=client,
    ):
        with pytest.raises(SupabaseError) as error:
            await SupabaseREST().call_rpc(
                "reserve_ai_request",
                "user-access-token",
                operation="vision",
            )

    assert error.value.status_code == 403
    assert str(error.value) == "Accès Supabase refusé."


@pytest.mark.asyncio
async def test_rpc_handles_network_timeout(supabase_settings):
    client = FakeAsyncClient(
        error=httpx.TimeoutException("timeout")
    )

    with patch(
        "app.core.supabase.httpx.AsyncClient",
        return_value=client,
    ):
        with pytest.raises(
            SupabaseError,
            match="Le service Supabase ne répond pas",
        ):
            await SupabaseREST().call_rpc(
                "reserve_ai_request",
                "user-access-token",
                operation="vision",
            )
