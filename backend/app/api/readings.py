from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import DbSession, IsWebClient, Now
from app.core.clock import ensure_utc
from app.schemas.readings import LatestReadingOut, ReadingCreated, ReadingIn, ReadingOut
from app.services.container_config import get_config
from app.services.device import touch_device
from app.services.readings import add_reading, latest_reading, readings_for_chart

router = APIRouter(prefix="/api/readings", tags=["readings"])

DEFAULT_RANGE = timedelta(hours=24)


@router.post("", response_model=ReadingCreated, status_code=status.HTTP_201_CREATED)
def create_reading(payload: ReadingIn, db: DbSession, now: Now, web: IsWebClient) -> ReadingCreated:
    """Recibe los litros restantes ya calculados por el ESP32."""
    reading = add_reading(db, payload.liters, payload.timestamp, now)
    if not web:
        touch_device(db, now)
    return ReadingCreated(id=reading.id, liters=reading.liters)


@router.get("/latest", response_model=LatestReadingOut)
def read_latest(db: DbSession) -> LatestReadingOut:
    reading = latest_reading(db)
    if reading is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sin lecturas")
    config = get_config(db)
    capacity = config.capacity_l if config else None
    percentage = None
    if capacity:
        percentage = round(min(max(reading.liters / capacity * 100, 0.0), 100.0), 2)
    return LatestReadingOut(
        id=reading.id,
        liters=reading.liters,
        created_at=reading.created_at,
        capacity_l=capacity,
        percentage=percentage,
    )


@router.get("", response_model=list[ReadingOut])
def list_readings(
    db: DbSession,
    now: Now,
    from_: Annotated[datetime | None, Query(alias="from")] = None,
    to: Annotated[datetime | None, Query()] = None,
) -> list[ReadingOut]:
    """Lecturas del rango (por defecto, últimas 24 h).

    Incluye como primer elemento la última lectura anterior a `from`, que es el
    valor vigente al inicio del rango.
    """
    end = ensure_utc(to) if to else now
    start = ensure_utc(from_) if from_ else end - DEFAULT_RANGE
    if start >= end:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "`from` debe ser anterior a `to`"
        )
    return [ReadingOut.model_validate(r) for r in readings_for_chart(db, start, end)]
