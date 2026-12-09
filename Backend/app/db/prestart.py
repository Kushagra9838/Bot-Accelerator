"""Migrate and seed the database before the app serves traffic.

Runs under a Postgres advisory lock so that several workers or replicas
starting at once don't race each other.
"""

import asyncio
import logging
from pathlib import Path

from alembic.config import Config
from sqlalchemy import func, select

from alembic import command
from app.core.config import BACKEND_DIR
from app.db.seed import seed_default_admin
from app.db.session import engine

logger = logging.getLogger(__name__)

ALEMBIC_INI: Path = BACKEND_DIR / "alembic.ini"
PRESTART_LOCK_ID = 727_001


async def prepare_database() -> None:
    cfg = Config(str(ALEMBIC_INI))

    def upgrade(connection):
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")

    async with engine.connect() as conn:
        await conn.execute(select(func.pg_advisory_lock(PRESTART_LOCK_ID)))
        await conn.commit()
        try:
            await conn.run_sync(upgrade)
            await conn.commit()
            await seed_default_admin()
        finally:
            await conn.execute(select(func.pg_advisory_unlock(PRESTART_LOCK_ID)))
            await conn.commit()
    logger.info("Database ready")


if __name__ == "__main__":
    # Allows running it standalone: `python -m app.db.prestart`
    from app.core.logging import setup_logging

    setup_logging()
    asyncio.run(prepare_database())
