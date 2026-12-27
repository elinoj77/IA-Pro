import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.auth import get_current_user


@pytest.fixture
def client_without_auth_override():
    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides.pop(get_current_user, None)

    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)


@pytest.mark.parametrize(
    "path,payload",
    [
        ("/chat", {"message": "Bonjour"}),
        (
            "/vision",
            {
                "image_base64": "aGVsbG8=",
                "mime_type": "image/png",
                "prompt": "Décris cette image",
            },
        ),
        (
            "/generate-image",
            {"prompt": "Un paysage"},
        ),
    ],
)
def test_protected_routes_reject_missing_token(
    client_without_auth_override,
    path,
    payload,
):
    response = client_without_auth_override.post(
        path,
        json=payload,
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/health",
        "/engines",
    ],
)
def test_public_routes_remain_accessible(
    client_without_auth_override,
    path,
):
    response = client_without_auth_override.get(path)

    assert response.status_code == 200
