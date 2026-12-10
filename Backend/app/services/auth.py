import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token, hash_password, session_version, verify_password
from app.models import Admin, Tenant, TenantRole, TenantStatus, TenantUser
from app.schemas.auth import TokenResponse

# Verified against when the email is unknown, so response time doesn't reveal
# which emails exist.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


class AuthError(Exception):
    pass


@dataclass(frozen=True)
class Principal:
    """Who is signed in to the console: the platform's super admin, or a user of one tenant."""

    kind: Literal["admin", "tenant_user"]
    id: uuid.UUID
    email: str
    name: str | None = None
    tenant_id: uuid.UUID | None = None  # tenant users only
    role: str | None = None  # tenant users only: "owner" | "member"

    @property
    def is_admin(self) -> bool:
        return self.kind == "admin"

    @property
    def is_owner(self) -> bool:
        return self.kind == "tenant_user" and self.role == TenantRole.OWNER

    def stamp(self, prefix: str) -> dict[str, uuid.UUID]:
        """Column values recording who did something, e.g. stamp("created_by") ->
        {"created_by_admin_id": id} or {"created_by_user_id": id}."""
        return {f"{prefix}_{'admin' if self.is_admin else 'user'}_id": self.id}

    @classmethod
    def of_admin(cls, admin: Admin) -> Principal:
        return cls("admin", admin.id, admin.email)

    @classmethod
    def of_user(cls, user: TenantUser) -> Principal:
        return cls("tenant_user", user.id, user.email, user.name, user.tenant_id, user.role)


async def authenticate_admin(db: AsyncSession, email: str, password: str) -> Admin:
    admin = await db.scalar(select(Admin).where(Admin.email == email.lower()))
    if admin is None:
        verify_password(password, _DUMMY_HASH)
        raise AuthError("Invalid email or password")
    if not verify_password(password, admin.password_hash) or not admin.is_active:
        raise AuthError("Invalid email or password")
    return admin


SUSPENDED_MESSAGE = "This account is suspended. Please contact support."


async def authenticate_tenant_user(db: AsyncSession, email: str, password: str) -> TenantUser:
    row = (
        await db.execute(
            select(TenantUser, Tenant)
            .join(Tenant, Tenant.id == TenantUser.tenant_id)
            .where(TenantUser.email == email.lower(), Tenant.deleted_at.is_(None))
        )
    ).first()
    if row is None:
        verify_password(password, _DUMMY_HASH)
        raise AuthError("Invalid email or password")
    user, tenant = row
    if not verify_password(password, user.password_hash) or not user.is_active:
        raise AuthError("Invalid email or password")
    # Checked after the password, so this doesn't reveal which emails exist.
    if tenant.status == TenantStatus.SUSPENDED:
        raise AuthError(SUSPENDED_MESSAGE)
    user.last_login_at = datetime.now(UTC)
    await db.commit()
    return user


def issue_token(account: Admin | TenantUser) -> TokenResponse:
    token_type = "admin" if isinstance(account, Admin) else "tenant"
    return TokenResponse(
        access_token=create_access_token(
            str(account.id), token_type, session_version(account.password_changed_at)
        ),
        expires_in=settings.access_token_expire_minutes * 60,
    )


async def change_password(
    db: AsyncSession, account: Admin | TenantUser, current_password: str, new_password: str
) -> None:
    if not verify_password(current_password, account.password_hash):
        raise AuthError("Current password is incorrect")
    if current_password == new_password:
        raise AuthError("New password must differ from the current one")
    account.password_hash = hash_password(new_password)
    account.password_changed_at = datetime.now(UTC)
    await db.commit()
