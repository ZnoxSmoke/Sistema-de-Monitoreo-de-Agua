"""Configuración de la aplicación leída desde variables de entorno o `backend/.env`."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]

# Rangos de capacidad (litros) por perfil. `real` es el del tinaco y es el valor por
# defecto; `banco` es un banco de pruebas para recipientes pequeños y solo debe usarse en
# una instancia aparte con su propia base (`agua_banco`). Ver AGENTS.md, sección 4.1.
CapacityProfile = Literal["real", "banco"]
CAPACITY_PROFILES: dict[str, tuple[float, float]] = {
    "real": (450.0, 2500.0),
    "banco": (0.5, 6.0),
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str
    database_url_test: str | None = None
    # Orígenes permitidos para CORS, separados por comas.
    cors_origins: str = "http://localhost:5173"
    # Segundos sin consultas de config para considerar desconectado al dispositivo.
    device_offline_seconds: int = 30
    # Cada cuánto corre el job de retención dentro de la API (0 = desactivado).
    retention_interval_seconds: int = 3600
    # Perfil de capacidad: `real` (450–2500 L) o `banco` (0.5–6 L, recipientes de prueba).
    capacity_profile: CapacityProfile = "real"

    @property
    def capacity_limits(self) -> tuple[float, float]:
        return CAPACITY_PROFILES[self.capacity_profile]

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
