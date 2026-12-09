import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import generate_public_key
from app.models import Bot, BotStatus
from app.schemas.bot import BotConfig, BotCreate, BotUpdate
from app.services.provider_keys import configured_providers
from app.services.tenants import get_tenant

PROVIDER_LABELS = {"anthropic": "Anthropic", "openai": "OpenAI", "google": "Google Gemini", "xai": "xAI Grok"}


async def _ensure_key_for_active(db: AsyncSession, tenant_id: uuid.UUID, status: str, config: dict) -> None:
    """An active bot must have a tenant API key for its provider."""
    if status != BotStatus.ACTIVE:
        return
    provider = config["model"]["provider"]
    if provider not in await configured_providers(db, tenant_id):
        raise ConflictError(
            f"Add a {PROVIDER_LABELS.get(provider, provider)} API key for this tenant before activating this bot"
        )


def _merge_config(current: dict, patch: dict) -> dict:
    """Shallow-merge each config section, then re-validate the whole config."""
    merged = BotConfig.model_validate(current).model_dump(mode="json")
    for section, fields in patch.items():
        merged[section].update(fields)
    return BotConfig.model_validate(merged).model_dump(mode="json")


async def create_bot(db: AsyncSession, tenant_id: uuid.UUID, data: BotCreate) -> Bot:
    await get_tenant(db, tenant_id)
    config = data.config.model_dump(mode="json")
    await _ensure_key_for_active(db, tenant_id, data.status, config)
    bot = Bot(
        tenant_id=tenant_id,
        name=data.name,
        description=data.description,
        status=data.status,
        public_key=generate_public_key(),
        config=config,
    )
    db.add(bot)
    await db.commit()
    await db.refresh(bot)
    return bot


async def list_bots(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    *,
    search: str | None,
    status: BotStatus | None,
    limit: int,
    offset: int,
) -> tuple[list[Bot], int]:
    await get_tenant(db, tenant_id)
    query = select(Bot).where(Bot.tenant_id == tenant_id, Bot.deleted_at.is_(None))
    if search:
        query = query.where(Bot.name.icontains(search, autoescape=True))
    if status:
        query = query.where(Bot.status == status)

    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    rows = await db.scalars(query.order_by(Bot.created_at.desc()).limit(limit).offset(offset))
    return list(rows), total or 0


async def get_bot(db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID) -> Bot:
    await get_tenant(db, tenant_id)
    bot = await db.scalar(
        select(Bot).where(Bot.id == bot_id, Bot.tenant_id == tenant_id, Bot.deleted_at.is_(None))
    )
    if bot is None:
        raise NotFoundError("Bot not found")
    return bot


async def update_bot(db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID, data: BotUpdate) -> Bot:
    bot = await get_bot(db, tenant_id, bot_id)
    changes = data.model_dump(exclude_unset=True, mode="json")
    if "config" in changes:
        bot.config = _merge_config(bot.config, changes.pop("config"))
    for field, value in changes.items():
        setattr(bot, field, value)
    await _ensure_key_for_active(db, tenant_id, bot.status, bot.config)
    await db.commit()
    await db.refresh(bot)
    return bot


async def rotate_public_key(db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID) -> Bot:
    """Issues a new embed key; widgets using the old key stop working."""
    bot = await get_bot(db, tenant_id, bot_id)
    bot.public_key = generate_public_key()
    await db.commit()
    await db.refresh(bot)
    return bot


async def delete_bot(db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID) -> None:
    bot = await get_bot(db, tenant_id, bot_id)
    bot.deleted_at = func.now()
    await db.commit()
