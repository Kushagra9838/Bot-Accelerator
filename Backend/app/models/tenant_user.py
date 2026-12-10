import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class TenantRole(StrEnum):
    OWNER = "owner"  # everything in the tenant, including team and provider keys
    MEMBER = "member"  # bots, knowledge, tools and API keys


class TenantUser(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Someone who signs in to manage one tenant's bots. Created by accepting an invite."""

    __tablename__ = "tenant_users"
    __table_args__ = (CheckConstraint("role IN ('owner', 'member')", name="role"),)

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    # One account belongs to one tenant, so emails are unique across all tenants.
    email: Mapped[str] = mapped_column(String(255), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default=TenantRole.MEMBER, server_default="member")
    is_active: Mapped[bool] = mapped_column(default=True, server_default="true")
    # Tokens issued before this moment are rejected.
    password_changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TenantInvite(UUIDPrimaryKeyMixin, Base):
    """A one-time link that lets someone create their account in a tenant. Only a hash is stored."""

    __tablename__ = "tenant_invites"
    __table_args__ = (
        CheckConstraint("role IN ('owner', 'member')", name="role"),
        # At most one open invite per email in a tenant; re-inviting replaces it.
        Index(
            "uq_tenant_invites_open",
            "tenant_id",
            "email",
            unique=True,
            postgresql_where=text("accepted_at IS NULL AND revoked_at IS NULL"),
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    email: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("admins.id", ondelete="SET NULL")
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
