from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import DbSession
from app.models import HistoryPeriod
from app.schemas.stats import HistoryPeriodOut

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("", response_model=list[HistoryPeriodOut])
def list_history(db: DbSession) -> list[HistoryPeriodOut]:
    """Periodos agregados (cada uno es una barra del histograma)."""
    rows = db.scalars(select(HistoryPeriod).order_by(HistoryPeriod.period_start))
    return [HistoryPeriodOut.model_validate(r) for r in rows]
