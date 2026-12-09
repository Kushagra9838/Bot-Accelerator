from arq import cron
from arq.connections import RedisSettings

from app.core.config import settings
from app.core.logging import setup_logging
from app.db.session import engine
from app.worker.tasks import ping, process_document, purge_deleted_bot_documents


async def startup(ctx) -> None:
    setup_logging()


async def shutdown(ctx) -> None:
    await engine.dispose()


class WorkerSettings:
    functions = [ping, process_document]
    cron_jobs = [cron(purge_deleted_bot_documents, minute={7}, run_at_startup=False)]  # hourly
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    on_startup = startup
    on_shutdown = shutdown
    job_timeout = 300  # seconds; large PDFs can take a while
    max_tries = 3
