"""Secret API keys that clients' backends use to call the chat API."""

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models import Bot, BotApiKey, Tenant
from app.services.auth import Principal
from app.services.bots import get_bot

KEY_PREFIX = "sk_"
_LAST_USED_RESOLUTION = timedelta(minutes=1)  # avoid a write on every request


def _hash(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode()).hexdigest()


async def create_key(
    db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID, name: str, by: Principal
) -> tuple[BotApiKey, str]:
    """Returns the row and the plaintext key. The plaintext is never stored or retrievable again."""
    await get_bot(db, tenant_id, bot_id)
    raw = KEY_PREFIX + secrets.token_urlsafe(32)
    key = BotApiKey(
        tenant_id=tenant_id,
        bot_id=bot_id,
        name=name,
        key_hash=_hash(raw),
        key_prefix=raw[:10],
        **by.stamp("created_by"),
    )
    db.add(key)
    await db.commit()
    await db.refresh(key)
    return key, raw


async def list_keys(db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID) -> list[BotApiKey]:
    await get_bot(db, tenant_id, bot_id)
    rows = await db.scalars(
        select(BotApiKey).where(BotApiKey.bot_id == bot_id).order_by(BotApiKey.created_at.desc())
    )
    return list(rows)


async def revoke_key(db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID, key_id: uuid.UUID) -> None:
    await get_bot(db, tenant_id, bot_id)
    key = await db.scalar(select(BotApiKey).where(BotApiKey.id == key_id, BotApiKey.bot_id == bot_id))
    if key is None:
        raise NotFoundError("API key not found")
    if key.revoked_at is None:
        key.revoked_at = datetime.now(UTC)
        await db.commit()


@dataclass
class KeyContext:
    """Who is calling the chat API: a client's backend (with its API key) or the widget (key is None)."""

    key: BotApiKey | None
    bot: Bot
    tenant: Tenant


async def authenticate(db: AsyncSession, raw_key: str) -> KeyContext | None:
    """Resolves a presented key to its bot. None if unknown, revoked, or its bot/tenant was deleted."""
    if not raw_key.startswith(KEY_PREFIX):
        return None
    row = (
        await db.execute(
            select(BotApiKey, Bot, Tenant)
            .join(Bot, Bot.id == BotApiKey.bot_id)
            .join(Tenant, Tenant.id == Bot.tenant_id)
            .where(
                BotApiKey.key_hash == _hash(raw_key),
                BotApiKey.revoked_at.is_(None),
                Bot.deleted_at.is_(None),
                Tenant.deleted_at.is_(None),
            )
        )
    ).first()
    if row is None:
        return None
    key, bot, tenant = row
    now = datetime.now(UTC)
    if key.last_used_at is None or now - key.last_used_at > _LAST_USED_RESOLUTION:
        await db.execute(update(BotApiKey).where(BotApiKey.id == key.id).values(last_used_at=now))
        await db.commit()
    return KeyContext(key, bot, tenant)
