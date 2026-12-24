from fastapi.testclient import TestClient

from app.main import app
from app.engines.manager import engine_manager


client = TestClient(app)


def test_conversation_engine_registered():
    assert "conversation" in engine_manager.list_engines()


def test_engine_list_endpoint():
    response = client.get("/engines")

    assert response.status_code == 200

    data = response.json()
    assert data["success"] is True
    assert "conversation" in data["engines"]


def test_unknown_engine_rejected():
    try:
        engine_manager.get_engine("unknown")
    except ValueError as error:
        assert "Moteur inconnu" in str(error)
    else:
        raise AssertionError("Un moteur inconnu a été accepté.")
