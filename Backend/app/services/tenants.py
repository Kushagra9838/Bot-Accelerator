import re
import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.models import Bot, Tenant, TenantProviderKey, TenantStatus
from app.schemas.tenant import TenantCreate, TenantUpdate


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:63].strip("-")


async def _ensure_slug_free(db: AsyncSession, slug: str, exclude_id: uuid.UUID | None = None) -> None:
    query = select(Tenant.id).where(Tenant.slug == slug, Tenant.deleted_at.is_(None))
    if exclude_id is not None:
        query = query.where(Tenant.id != exclude_id)
    if await db.scalar(query):
        raise ConflictError(f"Slug '{slug}' is already in use")


async def _commit(db: AsyncSession, slug: str) -> None:
    # Covers the race where another request takes the slug between check and commit.
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise ConflictError(f"Slug '{slug}' is already in use")


async def create_tenant(db: AsyncSession, data: TenantCreate) -> Tenant:
    slug = data.slug or slugify(data.name)
    if len(slug) < 2:
        raise InvalidInputError("Could not generate a slug from the name; provide one explicitly")
    await _ensure_slug_free(db, slug)

    tenant = Tenant(name=data.name, slug=slug, contact_email=data.contact_email, status=data.status)
    db.add(tenant)
    await _commit(db, slug)
    await db.refresh(tenant)
    return tenant


async def list_tenants(
    db: AsyncSession, *, search: str | None, status: TenantStatus | None, limit: int, offset: int
) -> tuple[list[Tenant], int]:
    query = select(Tenant).where(Tenant.deleted_at.is_(None))
    if search:
        query = query.where(
            or_(
                Tenant.name.icontains(search, autoescape=True),
                Tenant.slug.icontains(search, autoescape=True),
                Tenant.contact_email.icontains(search, autoescape=True),
            )
        )
    if status:
        query = query.where(Tenant.status == status)

    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    rows = await db.scalars(query.order_by(Tenant.created_at.desc()).limit(limit).offset(offset))
    return list(rows), total or 0


async def get_tenant(db: AsyncSession, tenant_id: uuid.UUID) -> Tenant:
    tenant = await db.scalar(select(Tenant).where(Tenant.id == tenant_id, Tenant.deleted_at.is_(None)))
    if tenant is None:
        raise NotFoundError("Tenant not found")
    return tenant


async def update_tenant(db: AsyncSession, tenant_id: uuid.UUID, data: TenantUpdate) -> Tenant:
    tenant = await get_tenant(db, tenant_id)
    changes = data.model_dump(exclude_unset=True)
    if "slug" in changes and changes["slug"] != tenant.slug:
        await _ensure_slug_free(db, changes["slug"], exclude_id=tenant.id)
    for field, value in changes.items():
        setattr(tenant, field, value)
    await _commit(db, tenant.slug)
    await db.refresh(tenant)
    return tenant


async def delete_tenant(db: AsyncSession, tenant_id: uuid.UUID) -> None:
    """Soft-deletes the tenant and all of its bots, and destroys its API keys."""
    tenant = await get_tenant(db, tenant_id)
    now = datetime.now(UTC)
    tenant.deleted_at = now
    await db.execute(
        update(Bot).where(Bot.tenant_id == tenant.id, Bot.deleted_at.is_(None)).values(deleted_at=now)
    )
    # Secrets aren't soft-deleted: a deleted tenant's API keys are removed for good.
    await db.execute(delete(TenantProviderKey).where(TenantProviderKey.tenant_id == tenant.id))
    await db.commit()
