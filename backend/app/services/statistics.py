"""Estadísticas ponderadas por tiempo sobre los litros restantes.

Como el dispositivo solo envía cambios, cada lectura se considera vigente hasta la
siguiente (o hasta el final del intervalo). El promedio y la desviación estándar se
ponderan por la duración de cada tramo, no por número de filas.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import fmean, pstdev

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import floor_day
from app.models import HistoryPeriod, Reading
from app.services.readings import reading_before, readings_between


@dataclass(frozen=True)
class Stats:
    avg: float
    std_dev: float
    max: float
    min: float
    samples: int


def time_weighted_stats(
    points: Sequence[tuple[datetime, float]],
    start: datetime,
    end: datetime,
    carry: float | None = None,
) -> Stats | None:
    """Calcula estadísticas del intervalo `[start, end]`.

    `points` son lecturas `(momento, litros)` ordenadas y dentro del intervalo.
    `carry` es el valor vigente al inicio (última lectura anterior a `start`).
    `samples` cuenta solo las lecturas dentro del intervalo.
    """
    series: list[tuple[datetime, float]] = []
    if carry is not None:
        series.append((start, carry))
    series.extend(points)
    if not series:
        return None

    segments: list[tuple[float, float]] = []  # (litros, duración en segundos)
    for i, (moment, value) in enumerate(series):
        seg_start = max(moment, start)
        seg_end = series[i + 1][0] if i + 1 < len(series) else end
        seg_end = min(max(seg_end, seg_start), end)
        segments.append((value, (seg_end - seg_start).total_seconds()))

    values = [v for v, _ in segments]
    total = sum(d for _, d in segments)
    if total <= 0:
        # Sin duración (p. ej. una sola lectura justo al final): promedio simple.
        avg, std = fmean(values), pstdev(values)
    else:
        avg = sum(v * d for v, d in segments) / total
        variance = sum(d * (v - avg) ** 2 for v, d in segments) / total
        std = math.sqrt(max(variance, 0.0))

    return Stats(avg=avg, std_dev=std, max=max(values), min=min(values), samples=len(points))


def stats_for_window(
    db: Session, start: datetime, end: datetime, *, include_end: bool = True
) -> Stats | None:
    rows = readings_between(db, start, end, include_end=include_end)
    previous = reading_before(db, start)
    return time_weighted_stats(
        [(r.created_at, r.liters) for r in rows],
        start,
        end,
        carry=previous.liters if previous is not None else None,
    )


def current_window_start(db: Session, now: datetime) -> datetime:
    """Inicio del periodo vigente (el que aún no se ha pasado al histórico).

    - Si hay históricos, empieza donde terminó el último periodo agregado.
    - Si no, empieza a medianoche UTC del día de la primera lectura.
    - Si no hay datos, empieza a medianoche UTC de hoy.
    """
    last_end = db.scalar(select(func.max(HistoryPeriod.period_end)))
    if last_end is None:
        first = db.scalar(select(func.min(Reading.created_at)))
        return floor_day(first if first is not None else now)

    has_carry = (
        db.scalar(select(func.count()).select_from(Reading).where(Reading.created_at < last_end))
        or 0
    ) > 0
    if has_carry:
        return last_end
    # Sin valor vigente: salta los días vacíos hasta la siguiente lectura.
    first_after = db.scalar(
        select(func.min(Reading.created_at)).where(Reading.created_at >= last_end)
    )
    if first_after is None:
        return last_end
    return max(last_end, floor_day(first_after))


@dataclass(frozen=True)
class CurrentStats:
    period_start: datetime
    period_end: datetime
    scheduled_end: datetime
    stats: Stats | None


def current_stats(db: Session, now: datetime, raw_retention_days: int) -> CurrentStats:
    start = current_window_start(db, now)
    return CurrentStats(
        period_start=start,
        period_end=now,
        scheduled_end=start + timedelta(days=raw_retention_days),
        stats=stats_for_window(db, start, now) if now > start else None,
    )
