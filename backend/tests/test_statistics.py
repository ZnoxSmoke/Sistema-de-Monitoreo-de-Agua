"""Pruebas de estadísticas ponderadas por tiempo con series ficticias conocidas."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.services.statistics import time_weighted_stats
from tests.conftest import FakeClock

T0 = datetime(2026, 1, 1, tzinfo=UTC)


def h(hours: float) -> datetime:
    return T0 + timedelta(hours=hours)


def test_empty_series_returns_none() -> None:
    assert time_weighted_stats([], T0, h(1)) is None


def test_constant_value() -> None:
    stats = time_weighted_stats([(T0, 500.0)], T0, h(5))
    assert stats is not None
    assert (stats.avg, stats.std_dev, stats.max, stats.min, stats.samples) == (
        500,
        0,
        500,
        500,
        1,
    )


def test_weighting_by_duration_not_by_rows() -> None:
    # 100 L durante 1 h y 200 L durante 3 h.
    stats = time_weighted_stats([(T0, 100.0), (h(1), 200.0)], T0, h(4))
    assert stats is not None
    assert stats.avg == pytest.approx(175.0)  # el promedio simple sería 150
    # var = (1·75² + 3·25²) / 4 = 1875
    assert stats.std_dev == pytest.approx(1875**0.5)
    assert (stats.max, stats.min, stats.samples) == (200, 100, 2)


def test_carry_value_counts_from_window_start() -> None:
    # Valor vigente 300 L desde antes; a las 2 h cambia a 100 L; fin a las 4 h.
    stats = time_weighted_stats([(h(2), 100.0)], T0, h(4), carry=300.0)
    assert stats is not None
    assert stats.avg == pytest.approx(200.0)
    assert (stats.max, stats.min, stats.samples) == (300, 100, 1)


def test_zero_duration_falls_back_to_simple_mean() -> None:
    stats = time_weighted_stats([(h(1), 10.0), (h(1), 20.0)], h(1), h(1))
    assert stats is not None
    assert stats.avg == pytest.approx(15.0)
    assert stats.std_dev == pytest.approx(5.0)


def test_stats_endpoint(client: TestClient, clock: FakeClock, configured: dict) -> None:
    base = clock.now
    client.post(
        "/api/readings", json={"liters": 1, "timestamp": (base - timedelta(hours=4)).isoformat()}
    )
    client.post(
        "/api/readings", json={"liters": 2, "timestamp": (base - timedelta(hours=3)).isoformat()}
    )

    body = client.get("/api/stats").json()
    # Periodo desde medianoche UTC del día de la primera lectura hasta ahora;
    # la primera lectura empieza a contar desde su propio momento.
    # liters=2 se clampea a 1.5 (capacidad del config): (1h·1.0 + 3h·1.5) / 4h = 1.375
    assert body["period_start"].startswith("2026-01-10T00:00:00")
    assert body["scheduled_end"].startswith("2026-01-13T00:00:00")
    assert body["avg"] == pytest.approx(1.375)
    assert body["samples"] == 2


def test_stats_endpoint_without_data(client: TestClient, configured: dict) -> None:
    body = client.get("/api/stats").json()
    assert body["avg"] is None and body["samples"] == 0


def test_stats_endpoint_without_config(client: TestClient) -> None:
    assert client.get("/api/stats").status_code == 404
