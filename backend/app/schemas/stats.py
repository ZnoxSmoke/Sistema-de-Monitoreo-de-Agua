from datetime import datetime

from pydantic import BaseModel, ConfigDict


class StatsOut(BaseModel):
    """Estadísticas ponderadas por tiempo del periodo vigente (litros restantes)."""

    period_start: datetime
    period_end: datetime
    # Fin previsto del periodo, cuando el job de retención lo agregará al histórico.
    scheduled_end: datetime
    avg: float | None
    std_dev: float | None
    max: float | None
    min: float | None
    samples: int


class HistoryPeriodOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    period_start: datetime
    period_end: datetime
    avg: float
    std_dev: float
    max: float
    min: float
    samples: int


class DeviceStatusOut(BaseModel):
    online: bool
    last_seen: datetime | None
