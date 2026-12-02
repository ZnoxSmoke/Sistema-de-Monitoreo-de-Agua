"""Rango de capacidad: estándar único de 0.5 a 6 L."""

import pytest
from fastapi.testclient import TestClient

from tests.conftest import VALID_CONFIG, WEB


def test_limits_endpoint(client: TestClient) -> None:
    assert client.get("/api/limits", headers=WEB).json() == {
        "capacity_min_l": 0.5,
        "capacity_max_l": 6,
    }


@pytest.mark.parametrize("capacity", [0.5, 2.25, 6])
def test_accepts_standard_range(client: TestClient, capacity: float) -> None:
    response = client.put("/api/config", json={**VALID_CONFIG, "capacity_l": capacity})
    assert response.status_code == 200, response.text
    # El CHECK de la base (migración 0003) también acepta el valor.
    assert client.get("/api/config", headers=WEB).json()["capacity_l"] == capacity


@pytest.mark.parametrize("capacity", [0.49, 6.01, 450, 1000])
def test_rejects_out_of_range_with_clear_message(client: TestClient, capacity: float) -> None:
    response = client.put("/api/config", json={**VALID_CONFIG, "capacity_l": capacity})
    assert response.status_code == 422
    detail = response.json()["detail"][0]
    assert detail["loc"][-1] == "capacity_l"
    assert "entre 0.5 y 6 L" in detail["msg"]


def test_small_container_readings(client: TestClient, configured: dict) -> None:
    assert client.post("/api/readings", json={"liters": 2.345}).status_code == 201
    latest = client.get("/api/readings/latest").json()
    assert latest["liters"] == 2.345
    assert latest["percentage"] == pytest.approx(39.08, abs=0.01)
    # Por encima de la capacidad (6 L) se acota.
    assert client.post("/api/readings", json={"liters": 7}).json()["liters"] == 6
