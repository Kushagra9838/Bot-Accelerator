import logging
import uuid

from app.db.session import SessionLocal
from app.services import documents as document_service

logger = logging.getLogger(__name__)


async def ping(ctx, message: str) -> str:
    return f"pong: {message}"


async def process_document(ctx, document_id: str) -> None:
    async with SessionLocal() as db:
        await document_service.process_document(db, uuid.UUID(document_id))


async def purge_deleted_bot_documents(ctx) -> None:
    async with SessionLocal() as db:
        count = await document_service.purge_deleted_bot_documents(db)
    if count:
        logger.info("Purged %s document(s) of deleted bots", count)
