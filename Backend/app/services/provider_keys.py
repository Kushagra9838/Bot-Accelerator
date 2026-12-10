import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import get_secret_box
from app.core.exceptions import NotFoundError
from app.models import Bot, BotStatus, Provider, TenantProviderKey
from app.schemas.provider_key import ProviderKeyStatus
from app.services.auth import Principal
from app.services.tenants import get_tenant


def _aad(tenant_id: uuid.UUID, provider: str) -> bytes:
    return f"tenant_provider_key:{tenant_id}:{provider}".encode()


def _status(provider: Provider, row: TenantProviderKey | None) -> ProviderKeyStatus:
    if row is None:
        return ProviderKeyStatus(provider=provider, configured=False)
    return ProviderKeyStatus(
        provider=provider, configured=True, key_hint=row.key_hint, updated_at=row.updated_at
    )


async def _get_row(db: AsyncSession, tenant_id: uuid.UUID, provider: str) -> TenantProviderKey | None:
    return await db.scalar(
        select(TenantProviderKey).where(
            TenantProviderKey.tenant_id == tenant_id, TenantProviderKey.provider == provider
        )
    )


async def list_key_status(db: AsyncSession, tenant_id: uuid.UUID) -> list[ProviderKeyStatus]:
    await get_tenant(db, tenant_id)
    rows = await db.scalars(select(TenantProviderKey).where(TenantProviderKey.tenant_id == tenant_id))
    by_provider = {row.provider: row for row in rows}
    return [_status(p, by_provider.get(p)) for p in Provider]


async def configured_providers(db: AsyncSession, tenant_id: uuid.UUID) -> set[str]:
    rows = await db.scalars(
        select(TenantProviderKey.provider).where(TenantProviderKey.tenant_id == tenant_id)
    )
    return set(rows)


async def set_key(
    db: AsyncSession, tenant_id: uuid.UUID, provider: Provider, api_key: str, by: Principal
) -> ProviderKeyStatus:
    await get_tenant(db, tenant_id)
    ciphertext = get_secret_box().encrypt(api_key, _aad(tenant_id, provider))
    row = await _get_row(db, tenant_id, provider)
    if row is None:
        row = TenantProviderKey(tenant_id=tenant_id, provider=provider)
        db.add(row)
    row.ciphertext = ciphertext
    row.key_hint = api_key[-4:]
    row.updated_by_admin_id = None
    row.updated_by_user_id = None
    for column, value in by.stamp("updated_by").items():
        setattr(row, column, value)
    await db.commit()
    await db.refresh(row)
    return _status(provider, row)


async def remove_key(db: AsyncSession, tenant_id: uuid.UUID, provider: Provider) -> int:
    """Deletes the key and deactivates the tenant's active bots that relied on it. Returns that count."""
    await get_tenant(db, tenant_id)
    row = await _get_row(db, tenant_id, provider)
    if row is None:
        raise NotFoundError("No key is stored for this provider")
    await db.delete(row)
    result = await db.execute(
        update(Bot)
        .where(
            Bot.tenant_id == tenant_id,
            Bot.deleted_at.is_(None),
            Bot.status == BotStatus.ACTIVE,
            Bot.config["model"]["provider"].astext == provider,
        )
        .values(status=BotStatus.INACTIVE)
    )
    await db.commit()
    return result.rowcount


async def get_decrypted_key(db: AsyncSession, tenant_id: uuid.UUID, provider: str) -> str | None:
    """Plaintext key for making a provider call. Keep it in memory only; never log or return it."""
    row = await _get_row(db, tenant_id, provider)
    if row is None:
        return None
    return get_secret_box().decrypt(row.ciphertext, _aad(tenant_id, provider))


async def reencrypt_all(db: AsyncSession) -> int:
    """Re-encrypts every key whose ciphertext isn't under the active master key. Returns the count."""
    box = get_secret_box()
    count = 0
    for row in await db.scalars(select(TenantProviderKey)):
        if box.key_id_of(row.ciphertext) == box.active_key_id:
            continue
        aad = _aad(row.tenant_id, row.provider)
        row.ciphertext = box.encrypt(box.decrypt(row.ciphertext, aad), aad)
        count += 1
    await db.commit()
    return count
