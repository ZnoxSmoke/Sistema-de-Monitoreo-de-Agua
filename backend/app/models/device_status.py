from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class DeviceStatus(Base):
    """Última vez que el dispositivo se comunicó con la API. Solo existe una fila (id = 1)."""

    __tablename__ = "device_status"
    __table_args__ = (CheckConstraint("id = 1", name="device_status_single_row"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
