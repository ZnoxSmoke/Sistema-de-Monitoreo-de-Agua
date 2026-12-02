"""Configuración de la aplicación leída desde variables de entorno o `backend/.env`."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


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

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
