from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

CAPACITY_MIN_L = 450
CAPACITY_MAX_L = 2500
RawRetentionDays = Literal[3, 5, 7]
HistoryRetentionWeeks = Literal[1, 2, 3, 4]


class ConfigIn(BaseModel):
    """Datos de la pantalla de setup."""

    model_config = ConfigDict(extra="ignore")

    capacity_l: float = Field(ge=CAPACITY_MIN_L, le=CAPACITY_MAX_L, allow_inf_nan=False)
    diameter_m: float = Field(gt=0, allow_inf_nan=False)
    height_m: float = Field(gt=0, allow_inf_nan=False)
    raw_retention_days: RawRetentionDays
    history_retention_weeks: HistoryRetentionWeeks

    @model_validator(mode="after")
    def history_longer_than_raw(self) -> Self:
        if self.history_retention_weeks * 7 <= self.raw_retention_days:
            raise ValueError("La retención de históricos debe ser mayor que la de los datos crudos")
        return self


class ConfigOut(BaseModel):
    """Respuesta plana de `GET /api/config` (la consume el ESP32)."""

    model_config = ConfigDict(from_attributes=True)

    capacity_l: float
    diameter_m: float
    height_m: float
    raw_retention_days: int
    history_retention_weeks: int
    version: int
    updated_at: datetime


class ConfigSaved(ConfigOut):
    """Respuesta de `PUT /api/config`: incluye la advertencia de volumen, si aplica."""

    computed_volume_l: float
    warning: str | None = None
