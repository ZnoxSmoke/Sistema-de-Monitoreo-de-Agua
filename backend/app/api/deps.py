"""Dependencias compartidas por los routers."""

from datetime import datetime
from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import Settings, get_settings
from app.core.db import get_db

# Valor del header `X-Client` que envía el frontend. Las peticiones sin él se
# consideran del dispositivo (ESP32 o simulador) y actualizan `last_seen`.
WEB_CLIENT = "web"


def get_now() -> datetime:
    """Hora actual en UTC (se sustituye en las pruebas)."""
    return utcnow()


def is_web_client(x_client: Annotated[str | None, Header()] = None) -> bool:
    return (x_client or "").strip().lower() == WEB_CLIENT


DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]
AppSettings = Annotated[Settings, Depends(get_settings)]
IsWebClient = Annotated[bool, Depends(is_web_client)]
