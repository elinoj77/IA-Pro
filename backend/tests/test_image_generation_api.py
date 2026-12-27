import base64
import io
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.engines.image_generation import CloudflareImageGenerationEngine


client = TestClient(app)


def valid_payload():
    return {
        "prompt": (
            "Un paysage magnifique de Madagascar, "
            "avec des montagnes et un coucher de soleil."
        )
    }


def create_test_image(image_format="PNG"):
    """Crée une petite image locale pour les tests."""

    buffer = io.BytesIO()

    image = Image.new(
        "RGB",
        (32, 32),
        color=(30, 120, 200),
    )

    image.save(buffer, format=image_format)

    return buffer.getvalue()


def test_image_generation_success():
    fake_image = "ZmFrZS1pbWFnZS1kYXRh"

    with patch(
        "app.main.engine_manager.generate_image",
        new_callable=AsyncMock,
    ) as mock_generate:

        mock_generate.return_value = fake_image

        response = client.post(
            "/generate-image",
            json=valid_payload(),
        )

    assert response.status_code == 200

    data = response.json()

    assert data["success"] is True
    assert data["image_base64"] == fake_image
    assert data["mime_type"] == "image/jpeg"
    assert data["model"] == (
        "@cf/black-forest-labs/flux-1-schnell"
    )

    mock_generate.assert_awaited_once_with(
        valid_payload()["prompt"]
    )


def test_image_generation_empty_prompt():
    response = client.post(
        "/generate-image",
        json={"prompt": "   "},
    )

    assert response.status_code == 422


def test_image_generation_missing_prompt():
    response = client.post(
        "/generate-image",
        json={},
    )

    assert response.status_code == 422


def test_image_generation_prompt_too_long():
    response = client.post(
        "/generate-image",
        json={"prompt": "A" * 2049},
    )

    assert response.status_code == 422


def test_image_generation_engine_error():
    with patch(
        "app.main.engine_manager.generate_image",
        new_callable=AsyncMock,
    ) as mock_generate:

        mock_generate.side_effect = RuntimeError(
            "Service Cloudflare indisponible."
        )

        response = client.post(
            "/generate-image",
            json=valid_payload(),
        )

    assert response.status_code == 503

    assert response.json()["detail"] == (
        "Service Cloudflare indisponible."
    )


def test_image_generation_value_error():
    with patch(
        "app.main.engine_manager.generate_image",
        new_callable=AsyncMock,
    ) as mock_generate:

        mock_generate.side_effect = ValueError(
            "Description invalide."
        )

        response = client.post(
            "/generate-image",
            json=valid_payload(),
        )

    assert response.status_code == 400

    assert response.json()["detail"] == (
        "Description invalide."
    )


def test_image_generation_whitespace_is_rejected():
    response = client.post(
        "/generate-image",
        json={"prompt": "     "},
    )

    assert response.status_code == 422


# ============================================================
# TESTS : CONVERSION JPEG
# ============================================================

def test_png_is_converted_to_valid_jpeg():
    """Vérifie la conversion PNG vers JPEG."""

    original_bytes = create_test_image("PNG")
    original_base64 = base64.b64encode(
        original_bytes
    ).decode("ascii")

    result = CloudflareImageGenerationEngine._normalize_image(
        original_base64
    )

    jpeg_bytes = base64.b64decode(
        result,
        validate=True,
    )

    assert jpeg_bytes.startswith(b"\xff\xd8")

    with Image.open(io.BytesIO(jpeg_bytes)) as image:
        assert image.format == "JPEG"
        assert image.mode == "RGB"
        assert image.size == (32, 32)
        image.load()


def test_jpeg_remains_valid_after_normalization():
    """Vérifie qu'un JPEG peut être normalisé à nouveau."""

    original_bytes = create_test_image("JPEG")

    original_base64 = base64.b64encode(
        original_bytes
    ).decode("ascii")

    result = CloudflareImageGenerationEngine._normalize_image(
        original_base64
    )

    jpeg_bytes = base64.b64decode(
        result,
        validate=True,
    )

    with Image.open(io.BytesIO(jpeg_bytes)) as image:
        assert image.format == "JPEG"
        image.load()


def test_invalid_base64_image_is_rejected():
    """Refuse un contenu Base64 invalide."""

    try:
        CloudflareImageGenerationEngine._normalize_image(
            "contenu-invalide!"
        )
    except RuntimeError as exc:
        assert "invalide" in str(exc).lower()
    else:
        raise AssertionError(
            "Une image Base64 invalide aurait dû être rejetée."
        )


def test_unsupported_image_format_is_rejected():
    """Refuse les formats non autorisés."""

    original_bytes = create_test_image("GIF")

    original_base64 = base64.b64encode(
        original_bytes
    ).decode("ascii")

    try:
        CloudflareImageGenerationEngine._normalize_image(
            original_base64
        )
    except RuntimeError as exc:
        assert "format" in str(exc).lower()
    else:
        raise AssertionError(
            "Le format GIF aurait dû être rejeté."
        )


def test_empty_image_is_rejected():
    """Refuse une image vide."""

    empty_base64 = base64.b64encode(b"").decode("ascii")

    try:
        CloudflareImageGenerationEngine._normalize_image(
            empty_base64
        )
    except RuntimeError as exc:
        assert "vide" in str(exc).lower()
    else:
        raise AssertionError(
            "Une image vide aurait dû être rejetée."
        )


def test_image_generation_rate_limit_returns_429(monkeypatch):
    from app.main import supabase

    monkeypatch.setattr(
        supabase,
        "call_rpc",
        AsyncMock(return_value={
            "allowed": False,
            "retry_after_seconds": 25,
        }),
    )

    with patch(
        "app.main.engine_manager.generate_image",
        new_callable=AsyncMock,
    ) as mock_generate:
        response = client.post(
            "/generate-image",
            json=valid_payload(),
        )

    assert response.status_code == 429
    assert response.headers["Retry-After"] == "25"
    mock_generate.assert_not_awaited()


def test_image_generation_rate_limit_unavailable_returns_503(monkeypatch):
    from app.main import supabase
    from app.core.supabase import SupabaseError

    monkeypatch.setattr(
        supabase,
        "call_rpc",
        AsyncMock(side_effect=SupabaseError("Supabase indisponible.")),
    )

    with patch(
        "app.main.engine_manager.generate_image",
        new_callable=AsyncMock,
    ) as mock_generate:
        response = client.post(
            "/generate-image",
            json=valid_payload(),
        )

    assert response.status_code == 503
    mock_generate.assert_not_awaited()
