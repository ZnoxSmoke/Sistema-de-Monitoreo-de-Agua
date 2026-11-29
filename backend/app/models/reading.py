from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Reading(Base):
    """Lectura cruda enviada por el dispositivo (solo llegan cambios mayores al umbral de envío)."""

    __tablename__ = "readings"
    __table_args__ = (Index("ix_readings_created_at", "created_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    liters: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
