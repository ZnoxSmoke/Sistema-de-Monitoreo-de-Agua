from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Estándar único del proyecto: recipientes de 0.1 a 2 L (AGENTS.md, sección 4.1).
CAPACITY_MIN_L = 0.1
CAPACITY_MAX_L = 2.0
RawRetentionDays = Literal[3, 5, 7]
HistoryRetentionWeeks = Literal[1, 2, 3, 4]


class ConfigIn(BaseModel):
    """Datos de la pantalla de setup."""

    model_config = ConfigDict(extra="ignore")

    capacity_l: float = Field(allow_inf_nan=False)
    diameter_m: float = Field(gt=0, allow_inf_nan=False)
    height_m: float = Field(gt=0, allow_inf_nan=False)
    raw_retention_days: RawRetentionDays
    history_retention_weeks: HistoryRetentionWeeks

    @field_validator("capacity_l")
    @classmethod
    def capacity_in_range(cls, value: float) -> float:
        """Capacidad entre 0.5 y 6 L, con un mensaje claro para el setup."""
        if not CAPACITY_MIN_L <= value <= CAPACITY_MAX_L:
            raise ValueError(
                f"La capacidad debe estar entre {CAPACITY_MIN_L:g} y {CAPACITY_MAX_L:g} L"
            )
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
    """Rango de capacidad aceptado (lo usa el setup del frontend)."""

    capacity_min_l: float
    capacity_max_l: float


class ConfigSaved(ConfigOut):
    """Respuesta de `PUT /api/config`: incluye la advertencia de volumen, si aplica."""

    computed_volume_l: float
    warning: str | None = None
