
import base64
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


@pytest.fixture
def valid_image_base64():
    image_bytes = b"fake-image-data"
    return base64.b64encode(image_bytes).decode("utf-8")


@pytest.fixture
def valid_payload(valid_image_base64):
    return {
        "image_base64": valid_image_base64,
        "mime_type": "image/png",
        "prompt": "Décris cette image.",
    }


def test_vision_success(valid_payload):
    with patch(
        "app.main.engine_manager.analyze_image",
        new_callable=AsyncMock,
    ) as mock_analyze:

        mock_analyze.return_value = "Une image de test."

        response = client.post(
            "/vision",
            json=valid_payload,
        )

    assert response.status_code == 200

    data = response.json()

    assert data["success"] is True
    assert data["analysis"] == "Une image de test."
    assert data["mime_type"] == "image/png"

    mock_analyze.assert_awaited_once()


def test_vision_invalid_base64(valid_payload):
    valid_payload["image_base64"] = "contenu-invalide!"

    response = client.post(
        "/vision",
        json=valid_payload,
    )

    assert response.status_code == 422


def test_vision_empty_image(valid_payload):
    valid_payload["image_base64"] = ""

    response = client.post(
        "/vision",
        json=valid_payload,
    )

    assert response.status_code == 422


def test_vision_unsupported_mime_type(valid_payload):
    valid_payload["mime_type"] = "image/gif"

    response = client.post(
        "/vision",
        json=valid_payload,
    )

    assert response.status_code == 422


def test_vision_empty_prompt(valid_payload):
    valid_payload["prompt"] = "   "

    response = client.post(
        "/vision",
        json=valid_payload,
    )

    assert response.status_code == 422


def test_vision_missing_fields():
    response = client.post(
        "/vision",
        json={},
    )

    assert response.status_code == 422


def test_vision_engine_error(valid_payload):
    with patch(
        "app.main.engine_manager.analyze_image",
        new_callable=AsyncMock,
    ) as mock_analyze:

        mock_analyze.side_effect = RuntimeError(
            "Service de vision indisponible."
        )

        response = client.post(
            "/vision",
            json=valid_payload,
        )

    assert response.status_code == 503

    assert response.json()["detail"] == (
        "Service de vision indisponible."
    )


def test_vision_value_error(valid_payload):
    with patch(
        "app.main.engine_manager.analyze_image",
        new_callable=AsyncMock,
    ) as mock_analyze:

        mock_analyze.side_effect = ValueError(
            "Format d'image invalide."
        )

        response = client.post(
            "/vision",
            json=valid_payload,
        )

    assert response.status_code == 400

    assert response.json()["detail"] == (
        "Format d'image invalide."
    )


def test_vision_image_too_large(valid_payload):
    valid_payload["image_base64"] = (
        "A" * 27962029
    )

    response = client.post(
        "/vision",
        json=valid_payload,
    )

    assert response.status_code == 422
