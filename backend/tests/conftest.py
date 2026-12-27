import pytest

from app.main import app
from app.core.auth import get_current_user


@pytest.fixture(autouse=True)
def authenticated_user_for_existing_tests():
    """
    Simule un utilisateur connecté pour les tests fonctionnels.
    Les tests de sécurité peuvent retirer cette simulation.
    """
    original_overrides = app.dependency_overrides.copy()

    app.dependency_overrides[get_current_user] = lambda: {
        "id": "test-user-id",
        "email": "test@iapro.local",
        "access_token": "test-access-token",
    }

    try:
        yield
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)


@pytest.fixture(autouse=True)
def mock_ai_rate_limit_for_existing_tests(monkeypatch):
    """Autorise les réservations RPC dans les tests fonctionnels."""
    from unittest.mock import AsyncMock

    monkeypatch.setattr(
        "app.main.supabase.call_rpc",
        AsyncMock(
            return_value={
                "allowed": True,
                "retry_after_seconds": 0,
                "remaining": 2,
                "limit": 3,
            }
        ),
    )
