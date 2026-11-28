"""Utilidades de tiempo. Todas las fechas se manejan en UTC."""

from datetime import UTC, datetime


def utcnow() -> datetime:
    return datetime.now(UTC)


def ensure_utc(value: datetime) -> datetime:
    """Convierte a UTC; una fecha sin zona horaria se interpreta como UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def floor_day(value: datetime) -> datetime:
    """Inicio del día (medianoche UTC) de la fecha dada."""
    return ensure_utc(value).replace(hour=0, minute=0, second=0, microsecond=0)
