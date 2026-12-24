
import base64
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.engines.vision import GroqVisionEngine


@pytest.fixture
def engine():
    return GroqVisionEngine()


@pytest.fixture
def valid_image():
    image_bytes = b"fake-image-data"
    encoded = base64.b64encode(image_bytes).decode("utf-8")
    return encoded


@pytest.mark.asyncio
async def test_missing_api_key(engine, valid_image):
    with patch("app.engines.vision.settings.GROQ_API_KEY", ""):
        with pytest.raises(RuntimeError, match="clé API Groq"):
            await engine.analyze_image(
                valid_image,
                "image/png",
                "Décris cette image.",
            )


@pytest.mark.asyncio
async def test_unsupported_mime_type(engine, valid_image):
    with patch("app.engines.vision.settings.GROQ_API_KEY", "test-key"):
        with pytest.raises(ValueError, match="Format non pris en charge"):
            await engine.analyze_image(
                valid_image,
                "image/gif",
                "Décris cette image.",
            )


@pytest.mark.asyncio
async def test_empty_image(engine):
    with patch("app.engines.vision.settings.GROQ_API_KEY", "test-key"):
        with pytest.raises(ValueError, match="vide ou invalide"):
            await engine.analyze_image(
                "",
                "image/png",
                "Décris cette image.",
            )


@pytest.mark.asyncio
async def test_invalid_base64(engine):
    with patch("app.engines.vision.settings.GROQ_API_KEY", "test-key"):
        with pytest.raises(ValueError, match="Base64"):
            await engine.analyze_image(
                "ceci-n-est-pas-du-base64!",
                "image/png",
                "Décris cette image.",
            )


@pytest.mark.asyncio
async def test_data_url_rejected(engine):
    with patch("app.engines.vision.settings.GROQ_API_KEY", "test-key"):
        with pytest.raises(ValueError, match="data URL"):
            await engine.analyze_image(
                "data:image/png;base64,AAAA",
                "image/png",
                "Décris cette image.",
            )


@pytest.mark.asyncio
async def test_empty_prompt_rejected(engine, valid_image):
    with patch("app.engines.vision.settings.GROQ_API_KEY", "test-key"):
        with pytest.raises(ValueError, match="obligatoire"):
            await engine.analyze_image(
                valid_image,
                "image/png",
                "   ",
            )


@pytest.mark.asyncio
async def test_prompt_too_long(engine, valid_image):
    with patch("app.engines.vision.settings.GROQ_API_KEY", "test-key"):
        with pytest.raises(ValueError, match="dépasse"):
            await engine.analyze_image(
                valid_image,
                "image/png",
                "A" * 10001,
            )


@pytest.mark.asyncio
async def test_image_too_large(engine):
    large_image = base64.b64encode(
        b"x" * (20 * 1024 * 1024 + 1)
    ).decode("ascii")

    with patch("app.engines.vision.settings.GROQ_API_KEY", "test-key"):
        with pytest.raises(ValueError, match="20 Mo"):
            await engine.analyze_image(
                large_image,
                "image/png",
                "Décris cette image.",
            )


@pytest.mark.asyncio
async def test_successful_analysis(engine, valid_image):
    mock_response = MagicMock()
    mock_response.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": "Une image de test."
                }
            }
        ]
    }
    mock_response.raise_for_status.return_value = None

    mock_client = AsyncMock()
    mock_client.post.return_value = mock_response

    with (
        patch("app.engines.vision.settings.GROQ_API_KEY", "test-key"),
        patch(
            "app.engines.vision.httpx.AsyncClient"
        ) as mock_client_class,
    ):
        mock_client_class.return_value.__aenter__.return_value = mock_client
        mock_client_class.return_value.__aexit__.return_value = False

        result = await engine.analyze_image(
            valid_image,
            "image/png",
            "Décris cette image.",
        )

    assert result == "Une image de test."
    mock_client.post.assert_awaited_once()


@pytest.mark.asyncio
async def test_http_401_error(engine, valid_image):
    request = httpx.Request("POST", engine.API_URL)
    response = httpx.Response(401, request=request)

    mock_client = AsyncMock()
    mock_client.post.side_effect = httpx.HTTPStatusError(
        "Unauthorized",
        request=request,
        response=response,
    )

    with (
        patch("app.engines.vision.settings.GROQ_API_KEY", "test-key"),
        patch(
            "app.engines.vision.httpx.AsyncClient"
        ) as mock_client_class,
    ):
        mock_client_class.return_value.__aenter__.return_value = mock_client
        mock_client_class.return_value.__aexit__.return_value = False

        with pytest.raises(RuntimeError, match="invalide"):
            await engine.analyze_image(
                valid_image,
                "image/png",
                "Décris cette image.",
            )


@pytest.mark.asyncio
async def test_http_429_error(engine, valid_image):
    request = httpx.Request("POST", engine.API_URL)
    response = httpx.Response(429, request=request)

    mock_client = AsyncMock()
    mock_client.post.side_effect = httpx.HTTPStatusError(
        "Too Many Requests",
        request=request,
        response=response,
    )

    with (
        patch("app.engines.vision.settings.GROQ_API_KEY", "test-key"),
        patch(
            "app.engines.vision.httpx.AsyncClient"
        ) as mock_client_class,
    ):
        mock_client_class.return_value.__aenter__.return_value = mock_client
        mock_client_class.return_value.__aexit__.return_value = False

        with pytest.raises(RuntimeError, match="Limite"):
            await engine.analyze_image(
                valid_image,
                "image/png",
                "Décris cette image.",
            )


@pytest.mark.asyncio
async def test_timeout_error(engine, valid_image):
    mock_client = AsyncMock()
    mock_client.post.side_effect = httpx.TimeoutException(
        "Timeout"
    )

    with (
        patch("app.engines.vision.settings.GROQ_API_KEY", "test-key"),
        patch(
            "app.engines.vision.httpx.AsyncClient"
        ) as mock_client_class,
    ):
        mock_client_class.return_value.__aenter__.return_value = mock_client
        mock_client_class.return_value.__aexit__.return_value = False

        with pytest.raises(RuntimeError, match="dépassé le délai"):
            await engine.analyze_image(
                valid_image,
                "image/png",
                "Décris cette image.",
            )


@pytest.mark.asyncio
async def test_network_error(engine, valid_image):
    mock_client = AsyncMock()
    mock_client.post.side_effect = httpx.ConnectError(
        "Connection failed"
    )

    with (
        patch("app.engines.vision.settings.GROQ_API_KEY", "test-key"),
        patch(
            "app.engines.vision.httpx.AsyncClient"
        ) as mock_client_class,
    ):
        mock_client_class.return_value.__aenter__.return_value = mock_client
        mock_client_class.return_value.__aexit__.return_value = False

        with pytest.raises(RuntimeError, match="Impossible de joindre"):
            await engine.analyze_image(
                valid_image,
                "image/png",
                "Décris cette image.",
            )
