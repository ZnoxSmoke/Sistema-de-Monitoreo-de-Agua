from fastapi import APIRouter

from app.schemas.config import CAPACITY_MAX_L, CAPACITY_MIN_L, LimitsOut

router = APIRouter(prefix="/api/limits", tags=["config"])


@router.get("", response_model=LimitsOut)
def read_limits() -> LimitsOut:
    """Rango de capacidad aceptado por el setup (estándar del proyecto: 0.1–2 L)."""
    return LimitsOut(capacity_min_l=CAPACITY_MIN_L, capacity_max_l=CAPACITY_MAX_L)
