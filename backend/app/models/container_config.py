from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Float, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class ContainerConfig(Base):
    """Configuración del contenedor. Solo existe una fila (id = 1)."""

    __tablename__ = "container_config"
    __table_args__ = (
        CheckConstraint("id = 1", name="container_config_single_row"),
        # Cubre ambos perfiles (banco 0.5–6 L y real 450–2500 L); el rango exacto del
        # perfil activo lo valida la API (schemas/config.py).
        CheckConstraint("capacity_l BETWEEN 0.5 AND 2500", name="capacity_range"),
        CheckConstraint("diameter_m > 0", name="diameter_positive"),
        CheckConstraint("height_m > 0", name="height_positive"),
        CheckConstraint("raw_retention_days IN (3, 5, 7)", name="raw_retention_options"),
        CheckConstraint(
            "history_retention_weeks IN (1, 2, 3, 4)", name="history_retention_options"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    capacity_l: Mapped[float] = mapped_column(Float, nullable=False)
    diameter_m: Mapped[float] = mapped_column(Float, nullable=False)
    height_m: Mapped[float] = mapped_column(Float, nullable=False)
    raw_retention_days: Mapped[int] = mapped_column(Integer, nullable=False)
    history_retention_weeks: Mapped[int] = mapped_column(Integer, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
