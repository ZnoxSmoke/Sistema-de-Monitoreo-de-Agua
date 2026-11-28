from fastapi import APIRouter

from app.api.deps import AppSettings, DbSession, Now
from app.schemas.stats import DeviceStatusOut
from app.services.device import get_device_status

router = APIRouter(prefix="/api/status", tags=["status"])


@router.get("", response_model=DeviceStatusOut)
def read_status(db: DbSession, now: Now, settings: AppSettings) -> DeviceStatusOut:
    """El dispositivo está en línea si consultó la API en los últimos ~30 s."""
    online, last_seen = get_device_status(db, now, settings.device_offline_seconds)
    return DeviceStatusOut(online=online, last_seen=last_seen)
