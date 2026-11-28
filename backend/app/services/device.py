"""Estado de conexión del dispositivo, determinado por `last_seen`."""

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models import DeviceStatus

STATUS_ID = 1


def touch_device(db: Session, now: datetime) -> None:
    """Registra que el dispositivo se comunicó con la API."""
    status = db.get(DeviceStatus, STATUS_ID)
    if status is None:
        db.add(DeviceStatus(id=STATUS_ID, last_seen_at=now))
    elif status.last_seen_at is None or now > status.last_seen_at:
        status.last_seen_at = now
    db.commit()


def get_device_status(
    db: Session, now: datetime, offline_after_s: int
) -> tuple[bool, datetime | None]:
    """Devuelve `(online, last_seen)`."""
    status = db.get(DeviceStatus, STATUS_ID)
    last_seen = status.last_seen_at if status else None
    if last_seen is None:
        return False, None
    online = now - last_seen <= timedelta(seconds=offline_after_s)
    return online, last_seen
