import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import DbSession, Queue, require_tenant_access
from app.models import BotStatus
from app.schemas.bot import BotConfig, BotCreate, BotRead, BotUpdate
from app.schemas.common import Page, PageParams
from app.services import bots as bot_service
from app.services import documents as document_service

router = APIRouter(
    prefix="/admin/tenants/{tenant_id}/bots",
    tags=["admin-bots"],
    dependencies=[Depends(require_tenant_access)],
)


@router.post("", response_model=BotRead, status_code=status.HTTP_201_CREATED)
async def create_bot(tenant_id: uuid.UUID, body: BotCreate, db: DbSession):
    return await bot_service.create_bot(db, tenant_id, body)


@router.get("", response_model=Page[BotRead])
async def list_bots(
    tenant_id: uuid.UUID,
    db: DbSession,
    page: Annotated[PageParams, Depends()],
    search: Annotated[str | None, Query(max_length=100)] = None,
    status: BotStatus | None = None,
):
    items, total = await bot_service.list_bots(
        db, tenant_id, search=search, status=status, limit=page.limit, offset=page.offset
    )
    return Page(items=items, total=total, limit=page.limit, offset=page.offset)


@router.get("/{bot_id}", response_model=BotRead)
async def get_bot(tenant_id: uuid.UUID, bot_id: uuid.UUID, db: DbSession):
    return await bot_service.get_bot(db, tenant_id, bot_id)


def _processing_settings(config: dict) -> tuple:
    """Settings that change how documents are chunked or embedded; changing any re-processes them."""
    rag = BotConfig.model_validate(config).rag
    return rag.embedding_provider, rag.chunk_size, rag.chunk_overlap


@router.patch("/{bot_id}", response_model=BotRead)
async def update_bot(tenant_id: uuid.UUID, bot_id: uuid.UUID, body: BotUpdate, db: DbSession, queue: Queue):
    """Partial update. Config sections are merged: only the fields you send change.

    Changing the embedding provider or chunking settings re-processes the bot's documents in the background.
    """
    before = _processing_settings((await bot_service.get_bot(db, tenant_id, bot_id)).config)
    bot = await bot_service.update_bot(db, tenant_id, bot_id, body)
    if _processing_settings(bot.config) != before:
        for document_id in await document_service.requeue_bot_documents(db, bot.id):
            await queue.enqueue_job("process_document", str(document_id))
    return bot


@router.post("/{bot_id}/rotate-key", response_model=BotRead)
async def rotate_public_key(tenant_id: uuid.UUID, bot_id: uuid.UUID, db: DbSession):
    """Issues a new public embed key. Widgets using the old key stop working."""
    return await bot_service.rotate_public_key(db, tenant_id, bot_id)


@router.delete("/{bot_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bot(tenant_id: uuid.UUID, bot_id: uuid.UUID, db: DbSession):
    await bot_service.delete_bot(db, tenant_id, bot_id)
