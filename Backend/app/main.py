from contextlib import asynccontextmanager

from arq import create_pool
from arq.connections import RedisSettings
from fastapi import FastAPI

from app.api.cors import SplitCORSMiddleware
from app.api.errors import register_exception_handlers
from app.api.routes import health, widget_script
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import setup_logging
from app.core.storage import get_storage
from app.db.prestart import prepare_database
from app.db.redis import redis_client
from app.db.session import engine

setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await prepare_database()
    if settings.s3_auto_create_bucket:
        await get_storage().ensure_bucket()
    app.state.arq = await create_pool(RedisSettings.from_dsn(settings.redis_url))
    yield
    await app.state.arq.aclose()
    await redis_client.aclose()
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title="BOT API",
        lifespan=lifespan,
        # Hide interactive docs in production.
        openapi_url=None if settings.is_production else "/openapi.json",
    )
    app.add_middleware(
        SplitCORSMiddleware,
        public_prefix=f"{settings.api_v1_prefix}/widget/",
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(widget_script.router)
    app.include_router(api_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
