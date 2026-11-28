"""Pruebas de contrato de `/api/readings`.

Los payloads se construyen tal como los enviaría el ESP32: JSON mínimo, números
enteros o decimales y, normalmente, sin `timestamp`.
"""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from tests.conftest import WEB, FakeClock

ESP32_HEADERS = {"Content-Type": "application/json"}


def post_raw(client: TestClient, body: bytes):
    return client.post("/api/readings", content=body, headers=ESP32_HEADERS)


@pytest.mark.parametrize(
    "body, expected", [(b'{"liters":512}', 512.0), (b'{"liters":512.37}', 512.37)]
)
def test_minimal_payload_without_timestamp(
    client: TestClient, clock: FakeClock, configured: dict, body: bytes, expected: float
) -> None:
    response = post_raw(client, body)
    assert response.status_code == 201
    assert response.json() == {"id": 1, "liters": expected}

    latest = client.get("/api/readings/latest", headers=WEB).json()
    assert datetime.fromisoformat(latest["created_at"]) == clock.now


def test_payload_with_timestamp_and_unknown_fields(client: TestClient, configured: dict) -> None:
    body = {"liters": 300, "timestamp": "2026-01-10T11:59:00Z", "rssi": -60, "fw": "1.0"}
    assert client.post("/api/readings", json=body).status_code == 201
    latest = client.get("/api/readings/latest").json()
    assert latest["created_at"].startswith("2026-01-10T11:59:00")


@pytest.mark.parametrize(
    "body",
    [
        b'{"liters":-0.5}',
        b'{"liters":"12"}',
        b'{"liters":true}',
        b'{"liters":null}',
        b"{}",
        b"no-json",
    ],
)
def test_invalid_payloads_return_422(client: TestClient, body: bytes) -> None:
    assert post_raw(client, body).status_code == 422


def test_value_above_capacity_is_clamped(client: TestClient, configured: dict) -> None:
    response = post_raw(client, b'{"liters":1500}')
    assert response.status_code == 201
    assert response.json()["liters"] == 1000
    assert client.get("/api/readings/latest").json()["percentage"] == 100


def test_limit_values_zero_and_capacity(client: TestClient, configured: dict) -> None:
    assert post_raw(client, b'{"liters":0}').json()["liters"] == 0
    assert client.get("/api/readings/latest").json()["percentage"] == 0
    assert post_raw(client, b'{"liters":1000}').json()["liters"] == 1000


def test_reading_accepted_without_config(client: TestClient) -> None:
    assert post_raw(client, b'{"liters":100}').status_code == 201
    latest = client.get("/api/readings/latest").json()
    assert latest["capacity_l"] is None and latest["percentage"] is None


def test_duplicate_with_timestamp_is_not_stored_twice(client: TestClient, configured: dict) -> None:
    body = {"liters": 400.5, "timestamp": "2026-01-10T11:00:00Z"}
    first = client.post("/api/readings", json=body)
    second = client.post("/api/readings", json=body)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    rows = client.get("/api/readings", params={"from": "2026-01-10T00:00:00Z"}).json()
    assert len(rows) == 1


def test_late_reading_is_ordered_by_its_timestamp(client: TestClient, configured: dict) -> None:
    client.post("/api/readings", json={"liters": 500, "timestamp": "2026-01-10T11:00:00Z"})
    # Llega después pero corresponde a un momento anterior.
    client.post("/api/readings", json={"liters": 600, "timestamp": "2026-01-10T10:00:00Z"})
    assert client.get("/api/readings/latest").json()["liters"] == 500
    rows = client.get("/api/readings", params={"from": "2026-01-10T00:00:00Z"}).json()
    assert [r["liters"] for r in rows] == [600, 500]


def test_future_timestamp_uses_server_time(
    client: TestClient, clock: FakeClock, configured: dict
) -> None:
    client.post("/api/readings", json={"liters": 10, "timestamp": "2030-01-01T00:00:00Z"})
    latest = client.get("/api/readings/latest").json()
    assert datetime.fromisoformat(latest["created_at"]) == clock.now


def test_latest_without_readings_returns_404(client: TestClient) -> None:
    assert client.get("/api/readings/latest").status_code == 404


def test_range_includes_value_in_force_at_start(client: TestClient, configured: dict) -> None:
    client.post("/api/readings", json={"liters": 800, "timestamp": "2026-01-09T08:00:00Z"})
    client.post("/api/readings", json={"liters": 790, "timestamp": "2026-01-10T09:00:00Z"})
    rows = client.get(
        "/api/readings", params={"from": "2026-01-10T00:00:00Z", "to": "2026-01-10T12:00:00Z"}
    ).json()
    assert [r["liters"] for r in rows] == [800, 790]


def test_range_with_from_after_to_returns_422(client: TestClient) -> None:
    params = {"from": "2026-01-10T12:00:00Z", "to": "2026-01-10T00:00:00Z"}
    assert client.get("/api/readings", params=params).status_code == 422
