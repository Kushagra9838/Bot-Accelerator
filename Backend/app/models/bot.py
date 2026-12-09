import uuid
from enum import StrEnum
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.tenant import Tenant


class BotStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class Bot(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "bots"
    __table_args__ = (CheckConstraint("status IN ('active', 'inactive')", name="status"),)

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default=BotStatus.ACTIVE, server_default="active")
    # Public identifier used by the embeddable chat widget. Safe to expose.
    public_key: Mapped[str] = mapped_column(String(64), unique=True)
    # Validated by app.schemas.bot.BotConfig (model / widget / embed / rag sections).
    config: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")

    tenant: Mapped[Tenant] = relationship(back_populates="bots", lazy="raise")
