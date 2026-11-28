"""Pruebas de `last_seen` y de la detección de desconexión (~30 s sin consultas)."""

from fastapi.testclient import TestClient

from tests.conftest import WEB, FakeClock


def test_offline_when_never_seen(client: TestClient) -> None:
    assert client.get("/api/status").json() == {"online": False, "last_seen": None}


def test_device_config_poll_marks_online_until_30s(
    client: TestClient, clock: FakeClock, configured: dict
) -> None:
    client.get("/api/config")  # consulta del dispositivo (sin X-Client)
    assert client.get("/api/status").json()["online"] is True

    clock.advance(seconds=30)
    assert client.get("/api/status").json()["online"] is True

    clock.advance(seconds=1)
    body = client.get("/api/status").json()
    assert body["online"] is False
    assert body["last_seen"] is not None


def test_poll_without_config_still_counts(client: TestClient) -> None:
    assert client.get("/api/config").status_code == 404
    assert client.get("/api/status").json()["online"] is True


def test_web_client_does_not_mark_device_online(client: TestClient, configured: dict) -> None:
    client.get("/api/config", headers=WEB)
    client.get("/api/config", headers={"X-Client": "WEB "})
    assert client.get("/api/status").json()["online"] is False


def test_reading_post_also_marks_online(client: TestClient, configured: dict) -> None:
    client.post("/api/readings", json={"liters": 100})
    assert client.get("/api/status").json()["online"] is True
