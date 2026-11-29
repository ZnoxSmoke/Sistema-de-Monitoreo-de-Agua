"""Punto de entrada de la API."""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import config, history, limits, readings, stats, status
from app.core.config import get_settings
from app.services.retention import run_retention_now

logger = logging.getLogger(__name__)


async def _retention_loop(interval_s: int) -> None:
    """Ejecuta el job de retención periódicamente sin bloquear la API."""
    while True:
        try:
            result = await asyncio.to_thread(run_retention_now)
            if result.periods_created or result.history_deleted:
                logger.info("Retención: %s", result)
        except Exception:
            logger.exception("Falló el job de retención")
        await asyncio.sleep(interval_s)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    interval = get_settings().retention_interval_seconds
    task = asyncio.create_task(_retention_loop(interval)) if interval > 0 else None
    yield
    if task is not None:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Sistema de detección del nivel del agua", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["Content-Type", "X-Client"],
    )
    for module in (config, limits, readings, stats, history, status):
        app.include_router(module.router)
    return app


app = create_app()
