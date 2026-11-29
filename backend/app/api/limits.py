from fastapi import APIRouter

from app.api.deps import AppSettings
from app.schemas.config import LimitsOut

router = APIRouter(prefix="/api/limits", tags=["config"])


@router.get("", response_model=LimitsOut)
def read_limits(settings: AppSettings) -> LimitsOut:
    """Rango de capacidad del perfil activo (`real` 450–2500 L o `banco` 0.5–6 L)."""
    low, high = settings.capacity_limits
    return LimitsOut(profile=settings.capacity_profile, capacity_min_l=low, capacity_max_l=high)
