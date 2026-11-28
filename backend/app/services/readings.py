"""Registro y consulta de lecturas crudas."""

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import ensure_utc
from app.models import Reading
from app.services.container_config import get_config

# Un timestamp más adelantado que esto respecto al servidor se considera reloj
# no confiable y se sustituye por la hora del servidor.
FUTURE_TOLERANCE = timedelta(seconds=60)
MAX_RANGE_ROWS = 10_000


def add_reading(db: Session, liters: float, timestamp: datetime | None, now: datetime) -> Reading:
    """Guarda la lectura recibida (los litros ya vienen calculados por el ESP32).

    - Sin `timestamp` se usa la hora del servidor (UTC).
    - Un valor por encima de la capacidad se acota a la capacidad.
    - Un duplicado exacto (mismo `timestamp` y litros) no se vuelve a insertar.
    """
    created_at = ensure_utc(timestamp) if timestamp is not None else now
    if created_at > now + FUTURE_TOLERANCE:
        created_at = now

    config = get_config(db)
    if config is not None and liters > config.capacity_l:
        liters = config.capacity_l

    if timestamp is not None:
        existing = db.scalar(
            select(Reading).where(Reading.created_at == created_at, Reading.liters == liters)
        )
        if existing is not None:
            return existing

    reading = Reading(liters=float(liters), created_at=created_at)
    db.add(reading)
    db.commit()
    db.refresh(reading)
    return reading


def latest_reading(db: Session) -> Reading | None:
    return db.scalar(select(Reading).order_by(Reading.created_at.desc(), Reading.id.desc()))


def reading_before(db: Session, moment: datetime) -> Reading | None:
    """Última lectura anterior a `moment` (el valor vigente en ese instante)."""
    return db.scalar(
        select(Reading)
        .where(Reading.created_at < moment)
        .order_by(Reading.created_at.desc(), Reading.id.desc())
    )


def readings_between(
    db: Session,
    start: datetime,
    end: datetime,
    *,
    include_end: bool = True,
    limit: int | None = None,
) -> list[Reading]:
    """Lecturas con `start <= created_at <= end` (o `< end`), en orden cronológico."""
    upper = Reading.created_at <= end if include_end else Reading.created_at < end
    query = (
        select(Reading)
        .where(Reading.created_at >= start, upper)
        .order_by(Reading.created_at, Reading.id)
    )
    if limit is not None:
        query = query.limit(limit)
    return list(db.scalars(query))


def readings_for_chart(db: Session, start: datetime, end: datetime) -> list[Reading]:
    """Lecturas del rango más la vigente al inicio, para dibujar la línea escalonada."""
    rows = readings_between(db, start, end, limit=MAX_RANGE_ROWS)
    previous = reading_before(db, start)
    return [previous, *rows] if previous is not None else rows
