"""Fixtures de pruebas. Siempre usan la base de datos de PRUEBAS (`DATABASE_URL_TEST`)."""

import os
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import BACKEND_DIR, get_settings


def _use_test_database() -> str:
    """Redirige toda la app a la base de pruebas antes de crear el motor."""
    settings = get_settings()
    url = os.environ.get("DATABASE_URL_TEST") or settings.database_url_test
    if not url:
        raise pytest.UsageError("Define DATABASE_URL_TEST para ejecutar las pruebas.")
    if url == settings.database_url:
        raise pytest.UsageError("DATABASE_URL_TEST debe ser distinta de DATABASE_URL.")
    os.environ["DATABASE_URL"] = url
    os.environ["RETENTION_INTERVAL_SECONDS"] = "0"
    get_settings.cache_clear()
    return url


TEST_DATABASE_URL = _use_test_database()
BASE_NOW = datetime(2026, 1, 10, 12, 0, tzinfo=UTC)
VALID_CONFIG = {
    "capacity_l": 1.5,
    "diameter_m": 0.2,
    "height_m": 0.19,
    "raw_retention_days": 3,
    "history_retention_weeks": 2,
}


@dataclass
class FakeClock:
    """Reloj controlable para las pruebas (sin esperar tiempo real)."""

    now: datetime = BASE_NOW

    def advance(self, **kwargs: float) -> datetime:
        self.now += timedelta(**kwargs)
        return self.now


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> None:
    """Aplica las migraciones desde cero: verifica que funcionan en una base limpia.

    Se recrea el esquema de la base de PRUEBAS en lugar de hacer `downgrade`, porque bajar
    migraciones con datos de una ejecución anterior puede violar CHECK antiguos.
    """
    engine = create_engine(TEST_DATABASE_URL)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    command.upgrade(config, "head")


@pytest.fixture
def db() -> Iterator[Session]:
    from app.core.db import get_sessionmaker

    session = get_sessionmaker()()
    session.execute(
        text("TRUNCATE readings, history_periods, container_config, device_status RESTART IDENTITY")
    )
    session.commit()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def client(db: Session, clock: FakeClock) -> Iterator[TestClient]:
    from app.api.deps import get_now
    from app.main import app

    app.dependency_overrides[get_now] = lambda: clock.now
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


WEB = {"X-Client": "web"}


@pytest.fixture
def configured(client: TestClient) -> dict:
    response = client.put("/api/config", json=VALID_CONFIG, headers=WEB)
    assert response.status_code == 200, response.text
    return response.json()
