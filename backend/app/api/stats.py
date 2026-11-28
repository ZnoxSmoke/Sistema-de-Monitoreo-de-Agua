from fastapi import APIRouter, HTTPException, status

from app.api.deps import DbSession, Now
from app.schemas.stats import StatsOut
from app.services.container_config import get_config
from app.services.statistics import current_stats

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("", response_model=StatsOut)
def read_stats(db: DbSession, now: Now) -> StatsOut:
    """Promedio y desviación estándar ponderados por tiempo, máximo y mínimo."""
    config = get_config(db)
    if config is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Configuración no definida")
    result = current_stats(db, now, config.raw_retention_days)
    stats = result.stats
    return StatsOut(
        period_start=result.period_start,
        period_end=result.period_end,
        scheduled_end=result.scheduled_end,
        avg=stats.avg if stats else None,
        std_dev=stats.std_dev if stats else None,
        max=stats.max if stats else None,
        min=stats.min if stats else None,
        samples=stats.samples if stats else 0,
    )
