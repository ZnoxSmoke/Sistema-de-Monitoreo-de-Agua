from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

# `strict` rechaza cadenas y booleanos; acepta enteros y decimales.
Liters = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]


class ReadingIn(BaseModel):
    """Payload del ESP32. Los campos desconocidos se ignoran."""

    model_config = ConfigDict(extra="ignore")

    liters: Liters
    timestamp: datetime | None = None


class ReadingCreated(BaseModel):
    """Respuesta mínima y plana de `POST /api/readings`."""

    id: int
    liters: float


class ReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    liters: float
    created_at: datetime


class LatestReadingOut(ReadingOut):
    capacity_l: float | None
    percentage: float | None
