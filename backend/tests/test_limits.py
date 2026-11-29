"""Perfiles de capacidad: `real` (450–2500 L, por defecto) y `banco` (0.5–6 L)."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from tests.conftest import VALID_CONFIG, WEB

BENCH_CONFIG = {**VALID_CONFIG, "capacity_l": 6, "diameter_m": 0.2, "height_m": 0.19}


@pytest.fixture
def bench_profile(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("CAPACITY_PROFILE", "banco")
    get_settings.cache_clear()
    yield
    monkeypatch.delenv("CAPACITY_PROFILE")
    get_settings.cache_clear()


def test_default_profile_is_real(client: TestClient) -> None:
    assert client.get("/api/limits", headers=WEB).json() == {
        "profile": "real",
        "capacity_min_l": 450,
        "capacity_max_l": 2500,
    }


def test_real_profile_rejects_small_containers(client: TestClient) -> None:
    response = client.put("/api/config", json=BENCH_CONFIG)
    assert response.status_code == 422
    assert "entre 450 y 2500 L" in response.text


def test_bench_limits(client: TestClient, bench_profile: None) -> None:
    assert client.get("/api/limits").json() == {
        "profile": "banco",
        "capacity_min_l": 0.5,
        "capacity_max_l": 6,
    }


@pytest.mark.parametrize("capacity", [0.5, 1.25, 6])
def test_bench_accepts_small_containers(
    client: TestClient, bench_profile: None, capacity: float
) -> None:
    response = client.put("/api/config", json={**BENCH_CONFIG, "capacity_l": capacity})
    assert response.status_code == 200, response.text
    # El CHECK de la base (migración 0002) también acepta el valor.
    assert client.get("/api/config", headers=WEB).json()["capacity_l"] == capacity


@pytest.mark.parametrize("capacity", [0.49, 6.01, 450, 1000])
def test_bench_rejects_out_of_range(
    client: TestClient, bench_profile: None, capacity: float
) -> None:
    response = client.put("/api/config", json={**BENCH_CONFIG, "capacity_l": capacity})
    assert response.status_code == 422
    assert "entre 0.5 y 6 L" in response.text


def test_bench_readings_clamped_and_percentage(client: TestClient, bench_profile: None) -> None:
    client.put("/api/config", json=BENCH_CONFIG)
    assert client.post("/api/readings", json={"liters": 2.345}).status_code == 201
    latest = client.get("/api/readings/latest").json()
    assert latest["liters"] == 2.345
    assert latest["percentage"] == pytest.approx(39.08, abs=0.01)
    # Por encima de la capacidad del recipiente se acota a 6 L.
    assert client.post("/api/readings", json={"liters": 7}).json()["liters"] == 6
