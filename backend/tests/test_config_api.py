"""Pruebas de `GET/PUT /api/config` con datos ficticios."""

import pytest
from fastapi.testclient import TestClient

from tests.conftest import VALID_CONFIG, WEB


def test_get_config_without_setup_returns_404(client: TestClient) -> None:
    assert client.get("/api/config").status_code == 404


def test_put_config_creates_and_increments_version(client: TestClient) -> None:
    first = client.put("/api/config", json=VALID_CONFIG, headers=WEB)
    assert first.status_code == 200
    assert first.json()["version"] == 1

    second = client.put("/api/config", json={**VALID_CONFIG, "capacity_l": 1.0}, headers=WEB)
    assert second.json()["version"] == 2
    assert client.get("/api/config", headers=WEB).json()["capacity_l"] == 1.0


def test_get_config_response_is_flat(client: TestClient, configured: dict) -> None:
    body = client.get("/api/config").json()
    assert set(body) == {
        "capacity_l",
        "diameter_m",
        "height_m",
        "raw_retention_days",
        "history_retention_weeks",
        "version",
        "updated_at",
    }
    assert all(not isinstance(v, (dict, list)) for v in body.values())


@pytest.mark.parametrize("capacity", [0.1, 2, 1.0])
def test_capacity_limits_accepted(client: TestClient, capacity: float) -> None:
    payload = {**VALID_CONFIG, "capacity_l": capacity}
    assert client.put("/api/config", json=payload).status_code == 200


@pytest.mark.parametrize(
    "override",
    [
        {"capacity_l": 0.09},
        {"capacity_l": 2.01},
        {"capacity_l": 450},
        {"capacity_l": "mil"},
        {"diameter_m": 0},
        {"diameter_m": -1},
        {"height_m": 0},
        {"raw_retention_days": 4},
        {"history_retention_weeks": 5},
        # La retención de históricos debe ser mayor que la de crudos.
        {"raw_retention_days": 7, "history_retention_weeks": 1},
    ],
)
def test_invalid_config_rejected(client: TestClient, override: dict) -> None:
    response = client.put("/api/config", json={**VALID_CONFIG, **override})
    assert response.status_code == 422


def test_volume_warning_does_not_block(client: TestClient) -> None:
    # 0.20 m x 0.19 m ≈ 5.97 L: con capacidad 1.5 L la diferencia es > 10 %, advierte pero guarda.
    ok = client.put("/api/config", json=VALID_CONFIG).json()
    assert ok["warning"] is not None
    assert ok["computed_volume_l"] == pytest.approx(5.969, abs=0.001)

    # Con 1.0 L declarados la diferencia sigue siendo > 10 %: advierte pero guarda.
    response = client.put("/api/config", json={**VALID_CONFIG, "capacity_l": 1.0})
    assert response.status_code == 200
    assert response.json()["warning"]
    assert client.get("/api/config").json()["capacity_l"] == 1.0
