"""Job de retención: agrega los datos crudos en históricos y limpia lo antiguo.

1. Cada periodo cerrado de N días (3, 5 o 7) se agrega en `history_periods` y después
   se borran sus lecturas crudas, en **una sola transacción por periodo**. Si algo falla,
   se revierte el periodo completo: no se pierden ni se duplican datos.
2. Se conserva la última lectura de cada periodo, porque es el valor vigente al iniciar
   el siguiente (la ponderación por tiempo la necesita).
3. Se borran los históricos cuyo fin es anterior a M semanas (1 a 4).

La fecha actual (`now`) es un parámetro para poder probarlo sin esperar días reales.

Uso manual: `python -m app.services.retention [--now 2026-01-10T00:00:00Z]`
"""

import argparse
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.clock import ensure_utc, utcnow
from app.models import HistoryPeriod, Reading
from app.services.container_config import get_config
from app.services.readings import reading_before
from app.services.statistics import Stats, current_window_start, stats_for_window

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RetentionResult:
    periods_created: int
    history_deleted: int


def _upsert_history(db: Session, start: datetime, end: datetime, stats: Stats) -> None:
    values = {
        "period_start": start,
        "period_end": end,
        "avg": stats.avg,
        "std_dev": stats.std_dev,
        "max": stats.max,
        "min": stats.min,
        "samples": stats.samples,
    }
    statement = insert(HistoryPeriod).values(**values)
    statement = statement.on_conflict_do_update(
        index_elements=[HistoryPeriod.period_start],
        set_={k: v for k, v in values.items() if k != "period_start"},
    )
    db.execute(statement)


def _purge_raw(db: Session, before: datetime) -> None:
    """Borra las lecturas anteriores a `before`, excepto la vigente en ese instante."""
    keep = reading_before(db, before)
    statement = delete(Reading).where(Reading.created_at < before)
    if keep is not None:
        statement = statement.where(Reading.id != keep.id)
    db.execute(statement)


def _purge_history(db: Session, before: datetime) -> int:
    result = db.execute(delete(HistoryPeriod).where(HistoryPeriod.period_end < before))
    return result.rowcount or 0


def run_retention(db: Session, now: datetime) -> RetentionResult:
    now = ensure_utc(now)
    config = get_config(db)
    if config is None:
        return RetentionResult(periods_created=0, history_deleted=0)

    window = timedelta(days=config.raw_retention_days)
    created = 0
    while True:
        start = current_window_start(db, now)
        end = start + window
        if end > now:
            break
        try:
            stats = stats_for_window(db, start, end, include_end=False)
            if stats is None:
                db.rollback()
                break  # No hay ningún dato que agregar.
            _upsert_history(db, start, end, stats)
            _purge_raw(db, end)
            db.commit()
        except Exception:
            db.rollback()
            raise
        created += 1

    try:
        cutoff = now - timedelta(weeks=config.history_retention_weeks)
        deleted = _purge_history(db, cutoff)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return RetentionResult(periods_created=created, history_deleted=deleted)


def run_retention_now() -> RetentionResult:
    """Ejecuta el job con una sesión propia y la hora actual (usado por la API y la CLI)."""
    from app.core.db import get_sessionmaker

    with get_sessionmaker()() as db:
        return run_retention(db, utcnow())


def main() -> None:
    from app.core.db import get_sessionmaker

    parser = argparse.ArgumentParser(description="Ejecuta el job de retención de datos.")
    parser.add_argument("--now", type=datetime.fromisoformat, default=None, help="Fecha ISO 8601")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    with get_sessionmaker()() as db:
        result = run_retention(db, args.now or utcnow())
    logger.info(
        "Periodos agregados: %s, históricos borrados: %s",
        result.periods_created,
        result.history_deleted,
    )


if __name__ == "__main__":
    main()
