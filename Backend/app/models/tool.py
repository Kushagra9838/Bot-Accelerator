import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class BotTool(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """An endpoint on the client's own backend that the bot may call to look up live data.

    The model only sees name, description and input_schema. The URL and signing secret stay
    server-side; every call is signed so the client can verify it came from us.
    """

    __tablename__ = "bot_tools"
    __table_args__ = (UniqueConstraint("bot_id", "name"),)

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    bot_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bots.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(Text)
    # JSON Schema (validated subset, see app.services.tools) for the arguments the model fills in.
    input_schema: Mapped[dict[str, Any]] = mapped_column(JSONB)
    url: Mapped[str] = mapped_column(Text)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=10, server_default="10")
    # Only offered in conversations with a user_id, which is sent to the endpoint as trusted context.
    requires_user: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    # HMAC signing secret, AES-256-GCM encrypted and bound to this tool's id.
    secret_ciphertext: Mapped[str] = mapped_column(Text)
    created_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("admins.id", ondelete="SET NULL")
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_users.id", ondelete="SET NULL")
    )


class ToolCallLog(UUIDPrimaryKeyMixin, Base):
    """One tool call made while answering a message. Response bodies are never stored."""

    __tablename__ = "tool_calls"
    __table_args__ = (Index("ix_tool_calls_bot_id_created_at", "bot_id", "created_at"),)

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    bot_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bots.id", ondelete="CASCADE"))
    tool_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bot_tools.id", ondelete="SET NULL"))
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("messages.id", ondelete="SET NULL"))
    tool_name: Mapped[str] = mapped_column(String(64))
    arguments: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # ok | error | timeout | blocked | invalid_arguments | rate_limited | unknown_tool
    status: Mapped[str] = mapped_column(String(30))
    http_status: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    response_bytes: Mapped[int | None] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
