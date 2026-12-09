"""Pruebas del job de retención con la fecha actual inyectada."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import HistoryPeriod, Reading
from app.schemas.config import ConfigIn
from app.services import retention
from app.services.container_config import save_config
from app.services.retention import run_retention

DAY0 = datetime(2026, 1, 1, tzinfo=UTC)


def day(n: float) -> datetime:
    return DAY0 + timedelta(days=n)


def configure(db: Session, raw_days: int = 3, weeks: int = 2) -> None:
    data = ConfigIn(
        capacity_l=1.5,
        diameter_m=0.2,
        height_m=0.19,
        raw_retention_days=raw_days,
        history_retention_weeks=weeks,
    )
    save_config(db, data, DAY0)


def add(db: Session, moment: datetime, liters: float) -> None:
    db.add(Reading(liters=liters, created_at=moment))
    db.commit()


def history(db: Session) -> list[HistoryPeriod]:
    return list(db.scalars(select(HistoryPeriod).order_by(HistoryPeriod.period_start)))


def count_readings(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Reading)) or 0


@pytest.fixture
def series(db: Session) -> None:
    """Una lectura por día durante 7 días: 1.5, 1.4, ..., 0.9 L."""
    configure(db)
    for i in range(7):
        add(db, day(i), 1.5 - 0.1 * i)


def test_aggregates_closed_periods_and_deletes_raw(db: Session, series: None) -> None:
    result = run_retention(db, now=day(7))

    assert result.periods_created == 2  # [d0, d3) y [d3, d6); [d6, d9) sigue vigente
    periods = history(db)
    assert [p.period_start for p in periods] == [day(0), day(3)]
    assert periods[0].avg == pytest.approx(1.4)  # 1.5, 1.4, 1.3 un día cada uno
    assert (periods[0].max, periods[0].min, periods[0].samples) == (1.5, 1.3, 3)
    assert periods[1].avg == pytest.approx(1.1)  # 1.2, 1.1, 1.0 un día cada uno

    # Quedan la lectura vigente al cierre (d5 = 1.0 L) y la del periodo actual (d6 = 0.9 L).
    remaining = db.scalars(select(Reading.liters).order_by(Reading.created_at)).all()
    assert remaining == [pytest.approx(1.0), pytest.approx(0.9)]


def test_is_idempotent(db: Session, series: None) -> None:
    run_retention(db, now=day(7))
    snapshot = [(p.period_start, p.avg) for p in history(db)]
    readings_after = count_readings(db)

    again = run_retention(db, now=day(7))
    assert again.periods_created == 0
    assert [(p.period_start, p.avg) for p in history(db)] == snapshot
    assert count_readings(db) == readings_after


def test_failure_midway_loses_nothing(
    db: Session, series: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken_purge(*_: object) -> None:
        raise RuntimeError("fallo simulado al borrar crudos")

    monkeypatch.setattr(retention, "_purge_raw", broken_purge)
    with pytest.raises(RuntimeError):
        run_retention(db, now=day(7))

    assert history(db) == []
    assert count_readings(db) == 7

    monkeypatch.undo()
    assert run_retention(db, now=day(7)).periods_created == 2


def test_stable_level_without_new_readings(db: Session) -> None:
    configure(db)
    add(db, day(0) + timedelta(hours=6), 1.5)

    result = run_retention(db, now=day(6))
    periods = history(db)
    assert result.periods_created == 2
    assert periods[1].avg == 1.5 and periods[1].samples == 0
    assert count_readings(db) == 1  # se conserva el valor vigente


def test_old_history_is_deleted(db: Session, series: None) -> None:
    run_retention(db, now=day(7))
    assert len(history(db)) == 2

    # Con retención de 2 semanas, en d20 el periodo d0-d3 (period_end=d3) es antiguo
    # porque day(20) - 14d = day(6) y d3 < d6. El periodo d3-d6 se conserva porque
    # su period_end=d6 >= day(6).
    result = run_retention(db, now=day(20))
    starts = [p.period_start for p in history(db)]
    assert result.history_deleted >= 1
    assert day(0) not in starts
    assert day(3) in starts  # d3-d6 se conserva: period_end=d6 >= day(6)
    assert all(p.period_end >= day(20) - timedelta(weeks=2) for p in history(db))


def test_without_config_does_nothing(db: Session) -> None:
    add(db, day(0), 2.5)
    assert run_retention(db, now=day(30)).periods_created == 0
    assert count_readings(db) == 1


def test_without_data_does_nothing(db: Session) -> None:
    configure(db)
    assert run_retention(db, now=day(30)).periods_created == 0
    assert history(db) == []
