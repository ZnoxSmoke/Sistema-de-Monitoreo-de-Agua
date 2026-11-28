from fastapi import APIRouter, HTTPException, status

from app.api.deps import DbSession, IsWebClient, Now
from app.schemas.config import ConfigIn, ConfigOut, ConfigSaved
from app.services.container_config import (
    cylinder_volume_l,
    get_config,
    save_config,
    volume_warning,
)
from app.services.device import touch_device

router = APIRouter(prefix="/api/config", tags=["config"])


@router.get("", response_model=ConfigOut)
def read_config(db: DbSession, now: Now, web: IsWebClient) -> ConfigOut:
    """Configuración actual. Si la consulta el dispositivo, actualiza su `last_seen`."""
    if not web:
        touch_device(db, now)
    config = get_config(db)
    if config is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Configuración no definida")
    return ConfigOut.model_validate(config)


@router.put("", response_model=ConfigSaved)
def update_config(data: ConfigIn, db: DbSession, now: Now) -> ConfigSaved:
    config = save_config(db, data, now)
    computed = cylinder_volume_l(config.diameter_m, config.height_m)
    return ConfigSaved(
        **ConfigOut.model_validate(config).model_dump(),
        computed_volume_l=round(computed, 1),
        warning=volume_warning(config.capacity_l, computed),
    )
