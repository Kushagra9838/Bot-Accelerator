import uuid
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Provider(StrEnum):
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    GOOGLE = "google"
    XAI = "xai"  # Grok; chat only (xAI has no embeddings API)


class TenantProviderKey(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A tenant's own API key for one LLM provider, encrypted at rest."""

    __tablename__ = "tenant_provider_keys"
    __table_args__ = (
        UniqueConstraint("tenant_id", "provider"),
        CheckConstraint("provider IN ('anthropic', 'openai', 'google', 'xai')", name="provider"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(20))
    # AES-256-GCM ciphertext from app.core.crypto, bound to (tenant_id, provider).
    ciphertext: Mapped[str] = mapped_column(Text)
    # Last 4 characters, so admins can recognise which key is stored.
    key_hint: Mapped[str] = mapped_column(String(8))
    updated_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("admins.id", ondelete="SET NULL")
    )
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_users.id", ondelete="SET NULL")
    )
