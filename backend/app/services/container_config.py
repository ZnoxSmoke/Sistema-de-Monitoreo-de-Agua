"""Lectura y guardado de la configuración del contenedor."""

import math
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import ContainerConfig
from app.schemas.config import ConfigIn

CONFIG_ID = 1
# Diferencia relativa a partir de la cual se advierte (sin bloquear el guardado).
VOLUME_WARNING_RATIO = 0.10


def get_config(db: Session) -> ContainerConfig | None:
    return db.get(ContainerConfig, CONFIG_ID)


def cylinder_volume_l(diameter_m: float, height_m: float) -> float:
    """Volumen geométrico del cilindro, solo para validar la capacidad declarada."""
    radius = diameter_m / 2
    return math.pi * radius**2 * height_m * 1000


def volume_warning(capacity_l: float, computed_l: float) -> str | None:
    if abs(computed_l - capacity_l) / capacity_l > VOLUME_WARNING_RATIO:
        return (
            f"El volumen calculado con el diámetro y la altura ({computed_l:.2f} L) "
            f"difiere más de un 10 % de la capacidad declarada ({capacity_l:.2f} L)."
        )
    return None


def save_config(db: Session, data: ConfigIn, now: datetime) -> ContainerConfig:
    """Crea o actualiza la única fila de configuración e incrementa `version`."""
    config = get_config(db)
    if config is None:
        config = ContainerConfig(id=CONFIG_ID, version=0)
        db.add(config)
    config.capacity_l = data.capacity_l
    config.diameter_m = data.diameter_m
    config.height_m = data.height_m
    config.raw_retention_days = data.raw_retention_days
    config.history_retention_weeks = data.history_retention_weeks
    config.version = (config.version or 0) + 1
    config.updated_at = now
    db.commit()
    db.refresh(config)
    return config
