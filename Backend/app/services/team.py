"""Tenant users and invites. The super admin or a tenant owner invites people; they set their own password."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.core.security import hash_password
from app.models import Tenant, TenantInvite, TenantRole, TenantStatus, TenantUser
from app.services.auth import Principal
from app.services.tenants import get_tenant

INVITE_PREFIX = "inv_"


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# ---------- invites ----------


async def create_invite(
    db: AsyncSession, tenant_id: uuid.UUID, email: str, role: TenantRole, by: Principal
) -> tuple[TenantInvite, str]:
    """Returns the invite and its one-time token (only shown now). Re-inviting an email replaces
    its open invite, so an old link stops working."""
    await get_tenant(db, tenant_id)
    email = email.lower()
    if await db.scalar(select(TenantUser.id).where(TenantUser.email == email)):
        raise ConflictError("Someone with this email already has an account")
    now = datetime.now(UTC)
    for old in await db.scalars(
        select(TenantInvite).where(
            TenantInvite.tenant_id == tenant_id,
            TenantInvite.email == email,
            TenantInvite.accepted_at.is_(None),
            TenantInvite.revoked_at.is_(None),
        )
    ):
        old.revoked_at = now
    await db.flush()

    token = INVITE_PREFIX + secrets.token_urlsafe(32)
    invite = TenantInvite(
        tenant_id=tenant_id,
        email=email,
        role=role,
        token_hash=_hash(token),
        expires_at=now + timedelta(days=settings.invite_expire_days),
        **by.stamp("created_by"),
    )
    db.add(invite)
    await db.commit()
    await db.refresh(invite)
    return invite, token


async def list_open_invites(db: AsyncSession, tenant_id: uuid.UUID) -> list[TenantInvite]:
    await get_tenant(db, tenant_id)
    rows = await db.scalars(
        select(TenantInvite)
        .where(
            TenantInvite.tenant_id == tenant_id,
            TenantInvite.accepted_at.is_(None),
            TenantInvite.revoked_at.is_(None),
        )
        .order_by(TenantInvite.created_at.desc())
    )
    return list(rows)


async def revoke_invite(db: AsyncSession, tenant_id: uuid.UUID, invite_id: uuid.UUID) -> None:
    invite = await db.scalar(
        select(TenantInvite).where(TenantInvite.id == invite_id, TenantInvite.tenant_id == tenant_id)
    )
    if invite is None or invite.accepted_at is not None:
        raise NotFoundError("Invite not found")
    if invite.revoked_at is None:
        invite.revoked_at = datetime.now(UTC)
        await db.commit()


async def _usable_invite(db: AsyncSession, token: str) -> tuple[TenantInvite, Tenant]:
    """The invite and tenant behind a token, if it can still be accepted. One error for every
    failure, so a guessed token reveals nothing."""
    row = (
        await db.execute(
            select(TenantInvite, Tenant)
            .join(Tenant, Tenant.id == TenantInvite.tenant_id)
            .where(TenantInvite.token_hash == _hash(token), Tenant.deleted_at.is_(None))
        )
    ).first()
    if row is None:
        raise NotFoundError("This invite link is invalid or has expired")
    invite, tenant = row
    if invite.accepted_at or invite.revoked_at or invite.expires_at <= datetime.now(UTC):
        raise NotFoundError("This invite link is invalid or has expired")
    if tenant.status == TenantStatus.SUSPENDED:
        raise NotFoundError("This invite link is invalid or has expired")
    return invite, tenant


async def preview_invite(db: AsyncSession, token: str) -> tuple[TenantInvite, Tenant]:
    return await _usable_invite(db, token)


async def accept_invite(db: AsyncSession, token: str, name: str, password: str) -> TenantUser:
    invite, _ = await _usable_invite(db, token)
    user = TenantUser(
        tenant_id=invite.tenant_id,
        email=invite.email,
        name=name,
        password_hash=hash_password(password),
        role=invite.role,
        last_login_at=datetime.now(UTC),
    )
    db.add(user)
    invite.accepted_at = datetime.now(UTC)
    try:
        await db.commit()
    except IntegrityError:  # the email got an account meanwhile (e.g. another invite accepted)
        await db.rollback()
        raise ConflictError("Someone with this email already has an account")
    await db.refresh(user)
    return user


# ---------- users ----------


async def list_users(db: AsyncSession, tenant_id: uuid.UUID) -> list[TenantUser]:
    await get_tenant(db, tenant_id)
    rows = await db.scalars(
        select(TenantUser).where(TenantUser.tenant_id == tenant_id).order_by(TenantUser.created_at)
    )
    return list(rows)


async def _get_user(db: AsyncSession, tenant_id: uuid.UUID, user_id: uuid.UUID) -> TenantUser:
    user = await db.scalar(
        select(TenantUser)
        .where(TenantUser.id == user_id, TenantUser.tenant_id == tenant_id)
        .with_for_update()
    )
    if user is None:
        raise NotFoundError("User not found")
    return user


async def _ensure_another_owner(db: AsyncSession, user: TenantUser) -> None:
    """A tenant must always keep at least one active owner, or nobody could manage it."""
    others = await db.scalar(
        select(func.count()).where(
            TenantUser.tenant_id == user.tenant_id,
            TenantUser.id != user.id,
            TenantUser.role == TenantRole.OWNER,
            TenantUser.is_active.is_(True),
        )
    )
    if not others:
        raise InvalidInputError("A tenant needs at least one active owner. Make someone else an owner first.")


async def update_user(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    role: TenantRole | None,
    is_active: bool | None,
) -> TenantUser:
    user = await _get_user(db, tenant_id, user_id)
    loses_owner = user.role == TenantRole.OWNER and user.is_active
    if loses_owner and ((role is not None and role != TenantRole.OWNER) or is_active is False):
        await _ensure_another_owner(db, user)
    if role is not None:
        user.role = role
    if is_active is not None:
        user.is_active = is_active
        if not is_active:
            user.password_changed_at = datetime.now(UTC)  # sign them out everywhere
    await db.commit()
    await db.refresh(user)
    return user


async def remove_user(db: AsyncSession, tenant_id: uuid.UUID, user_id: uuid.UUID) -> None:
    user = await _get_user(db, tenant_id, user_id)
    if user.role == TenantRole.OWNER and user.is_active:
        await _ensure_another_owner(db, user)
    await db.delete(user)
    await db.commit()
