"""Background loops started in the FastAPI lifespan (asyncio tasks, no Celery)."""

import asyncio
import logging

from pymongo.asynchronous.database import AsyncDatabase

from backend.app.config import get_settings
from backend.app.db.client import Doc
from backend.app.modules.aquasentinel import service as aquasentinel
from backend.app.modules.batches import anchor as chain_anchor
from backend.app.modules.freshtrack import service as freshtrack

log = logging.getLogger("irminsul.scheduler")
STALE_CHECK_EVERY_S = 60
HEAVY_RAIN_CHECK_EVERY_S = 3600  # forecasts are cached for 1 h anyway


async def stale_sensor_loop(db: AsyncDatabase[Doc]) -> None:
    while True:
        try:
            await freshtrack.check_stale(db)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Stale-sensor check failed")
        await asyncio.sleep(STALE_CHECK_EVERY_S)


async def heavy_rain_loop(db: AsyncDatabase[Doc]) -> None:
    await asyncio.sleep(30)  # let startup finish first
    while True:
        try:
            await aquasentinel.check_heavy_rain(db)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Heavy-rain check failed")
        await asyncio.sleep(HEAVY_RAIN_CHECK_EVERY_S)


async def chain_anchor_loop(db: AsyncDatabase[Doc]) -> None:
    """Take an anchor on a schedule when CHAIN_ANCHOR_INTERVAL_MINUTES is set (0 = off)."""
    settings = get_settings()
    if settings.chain_anchor_interval_minutes <= 0:
        return
    await asyncio.sleep(60)
    while True:
        try:
            await chain_anchor.create_anchor(db, settings, actor_id=None)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Scheduled chain anchor failed")
        await asyncio.sleep(settings.chain_anchor_interval_minutes * 60)
