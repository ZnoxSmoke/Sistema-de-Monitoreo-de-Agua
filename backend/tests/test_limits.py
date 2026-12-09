"""Rango de capacidad: estándar único de 0.1 a 2 L."""

import pytest
from fastapi.testclient import TestClient

from tests.conftest import VALID_CONFIG, WEB


def test_limits_endpoint(client: TestClient) -> None:
    assert client.get("/api/limits", headers=WEB).json() == {
        "capacity_min_l": 0.1,
        "capacity_max_l": 2,
    }


@pytest.mark.parametrize("capacity", [0.1, 2, 1.0])
def test_accepts_standard_range(client: TestClient, capacity: float) -> None:
    response = client.put("/api/config", json={**VALID_CONFIG, "capacity_l": capacity})
    assert response.status_code == 200, response.text
    # El CHECK de la base (migración 0003) también acepta el valor.
    assert client.get("/api/config", headers=WEB).json()["capacity_l"] == capacity


@pytest.mark.parametrize("capacity", [0.09, 2.01, 3.0, 1000])
def test_rejects_out_of_range_with_clear_message(client: TestClient, capacity: float) -> None:
    response = client.put("/api/config", json={**VALID_CONFIG, "capacity_l": capacity})
    assert response.status_code == 422
    detail = response.json()["detail"][0]
    assert detail["loc"][-1] == "capacity_l"
    assert "entre 0.1 y 2 L" in detail["msg"]


def test_small_container_readings(client: TestClient, configured: dict) -> None:
    assert client.post("/api/readings", json={"liters": 1.234}).status_code == 201
    latest = client.get("/api/readings/latest").json()
    assert latest["liters"] == 1.234
    assert latest["percentage"] == pytest.approx(82.27, abs=0.01)
    # Por encima de la capacidad (1.5 L) se acota.
    assert client.post("/api/readings", json={"liters": 2.5}).json()["liters"] == 1.5
