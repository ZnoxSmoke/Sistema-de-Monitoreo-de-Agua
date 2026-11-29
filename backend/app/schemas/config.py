from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.config import get_settings

RawRetentionDays = Literal[3, 5, 7]
HistoryRetentionWeeks = Literal[1, 2, 3, 4]


class ConfigIn(BaseModel):
    """Datos de la pantalla de setup."""

    model_config = ConfigDict(extra="ignore")

    capacity_l: float = Field(gt=0, allow_inf_nan=False)
    diameter_m: float = Field(gt=0, allow_inf_nan=False)
    height_m: float = Field(gt=0, allow_inf_nan=False)
    raw_retention_days: RawRetentionDays
    history_retention_weeks: HistoryRetentionWeeks

    @field_validator("capacity_l")
    @classmethod
    def capacity_in_profile_range(cls, value: float) -> float:
        """Rango del perfil activo: `real` 450–2500 L (por defecto) o `banco` 0.5–6 L."""
        low, high = get_settings().capacity_limits
        if not low <= value <= high:
            raise ValueError(f"La capacidad debe estar entre {low:g} y {high:g} L")
        return value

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


class LimitsOut(BaseModel):
    """Límites de validación del perfil activo (los usa el setup del frontend)."""

    profile: str
    capacity_min_l: float
    capacity_max_l: float


class ConfigSaved(ConfigOut):
    """Respuesta de `PUT /api/config`: incluye la advertencia de volumen, si aplica."""

    computed_volume_l: float
    warning: str | None = None
