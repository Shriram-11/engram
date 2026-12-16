from fastapi.testclient import TestClient

from engram.main import create_app


def test_health(tmp_path):
    with TestClient(create_app(tmp_path / "health.db")) as client:
        assert client.get("/health").json() == {"status": "ok"}
