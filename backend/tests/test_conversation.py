
import httpx
import pytest

from unittest.mock import AsyncMock, patch
from types import SimpleNamespace

from app.core.config import settings
from app.engines.conversation import GroqConversationEngine


class FakeAsyncClient:
    def __init__(self, response=None, error=None, **kwargs):
        self.response = response
        self.error = error
        self.post = AsyncMock(side_effect=self._post)

    async def _post(self, *args, **kwargs):
        if self.error:
            raise self.error
        return self.response

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


@pytest.mark.anyio
async def test_groq_successful_response():
    response = SimpleNamespace(
        raise_for_status=lambda: None,
        json=lambda: {
            "choices": [
                {
                    "message": {
                        "content": "Bonjour ! Je suis IA Pro."
                    }
                }
            ]
        },
    )

    fake_client = FakeAsyncClient(response=response)

    with patch.object(settings, "GROQ_API_KEY", "test-key"), \
         patch.object(
             settings,
             "GROQ_CHAT_MODEL",
             "openai/gpt-oss-120b",
         ), \
         patch(
             "app.engines.conversation.httpx.AsyncClient",
             return_value=fake_client,
         ):

        engine = GroqConversationEngine()
        result = await engine.generate("Bonjour")

    assert result == "Bonjour ! Je suis IA Pro."

    args, kwargs = fake_client.post.call_args

    assert args[0] == engine.API_URL

    assert kwargs["headers"]["Authorization"] == "Bearer test-key"
    assert kwargs["headers"]["Content-Type"] == "application/json"

    payload = kwargs["json"]

    assert payload["model"] == "openai/gpt-oss-120b"
    assert payload["messages"][0]["role"] == "system"
    assert payload["messages"][1]["role"] == "user"
    assert payload["messages"][1]["content"] == "Bonjour"

    assert payload["temperature"] == 0.6
    assert payload["max_completion_tokens"] == 2048


@pytest.mark.anyio
async def test_groq_missing_api_key():
    with patch.object(settings, "GROQ_API_KEY", ""):
        engine = GroqConversationEngine()

        with pytest.raises(RuntimeError, match="clé API Groq"):
            await engine.generate("Bonjour")


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (401, "invalide"),
        (429, "Limite de requêtes"),
        (503, "indisponible"),
    ],
)
async def test_groq_http_errors(status, expected):
    request = httpx.Request(
        "POST",
        "https://api.groq.com/openai/v1/chat/completions",
    )

    response = httpx.Response(
        status,
        request=request,
    )

    with patch.object(settings, "GROQ_API_KEY", "test-key"), \
         patch(
             "app.engines.conversation.httpx.AsyncClient",
             return_value=FakeAsyncClient(response=response),
         ):

        engine = GroqConversationEngine()

        with pytest.raises(RuntimeError, match=expected):
            await engine.generate("Bonjour")


@pytest.mark.anyio
async def test_groq_timeout():
    with patch.object(settings, "GROQ_API_KEY", "test-key"), \
         patch(
             "app.engines.conversation.httpx.AsyncClient",
             return_value=FakeAsyncClient(
                 error=httpx.TimeoutException("Timeout")
             ),
         ):

        engine = GroqConversationEngine()

        with pytest.raises(RuntimeError, match="dépassé le délai"):
            await engine.generate("Bonjour")


@pytest.mark.anyio
async def test_groq_network_error():
    with patch.object(settings, "GROQ_API_KEY", "test-key"), \
         patch(
             "app.engines.conversation.httpx.AsyncClient",
             return_value=FakeAsyncClient(
                 error=httpx.ConnectError("Network error")
             ),
         ):

        engine = GroqConversationEngine()

        with pytest.raises(RuntimeError, match="Impossible de joindre"):
            await engine.generate("Bonjour")


@pytest.mark.anyio
async def test_groq_history_is_sent_in_order():
    response = SimpleNamespace(
        raise_for_status=lambda: None,
        json=lambda: {
            "choices": [{"message": {"content": "Réponse avec contexte"}}]
        },
    )
    fake_client = FakeAsyncClient(response=response)

    with patch.object(settings, "GROQ_API_KEY", "test-key"), \
         patch(
             "app.engines.conversation.httpx.AsyncClient",
             return_value=fake_client,
         ):
        engine = GroqConversationEngine()
        history = [
            {"role": "user", "content": "Bonjour"},
            {"role": "assistant", "content": "Bonjour !"},
        ]
        result = await engine.generate("Comment vas-tu ?", history=history)

    assert result == "Réponse avec contexte"
    messages = fake_client.post.call_args.kwargs["json"]["messages"]
    assert messages[1:] == history + [
        {"role": "user", "content": "Comment vas-tu ?"}
    ]


@pytest.mark.anyio
async def test_groq_history_rejects_invalid_role():
    engine = GroqConversationEngine()

    with pytest.raises(ValueError):
        await engine.generate(
            "Bonjour",
            history=[{"role": "system", "content": "Instruction interdite"}],
        )


@pytest.mark.anyio
async def test_groq_history_rejects_invalid_message():
    engine = GroqConversationEngine()

    with pytest.raises(ValueError):
        await engine.generate(
            "Bonjour",
            history=[{"role": "user", "content": "   "}],
        )


@pytest.mark.anyio
async def test_groq_history_rejects_too_many_messages():
    engine = GroqConversationEngine()

    history = [
        {"role": "user", "content": f"Message {index}"}
        for index in range(21)
    ]

    with pytest.raises(ValueError):
        await engine.generate("Bonjour", history=history)


@pytest.mark.anyio
async def test_groq_history_rejects_oversized_context():
    engine = GroqConversationEngine()

    history = [
        {"role": "user", "content": "A" * 10001}
    ]

    with pytest.raises(ValueError):
        await engine.generate("Bonjour", history=history)
