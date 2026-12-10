import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class BotApiKey(UUIDPrimaryKeyMixin, Base):
    """A secret key a client's backend uses to call the chat API for one bot.

    Only a SHA-256 hash is stored; the key itself is shown once at creation. Keys are
    32 random bytes, so a plain hash is enough (no brute-force-able low-entropy secret).
    """

    __tablename__ = "bot_api_keys"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    bot_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bots.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    # First characters of the key (e.g. "sk_AbC123"), so admins can tell keys apart.
    key_prefix: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("admins.id", ondelete="SET NULL")
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_users.id", ondelete="SET NULL")
    )


class ConversationChannel(StrEnum):
    API = "api"  # a client's backend with a secret API key
    WIDGET = "widget"  # the embeddable widget, straight from a visitor's browser


class Conversation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "conversations"
    __table_args__ = (
        Index("ix_conversations_bot_id_last_message_at", "bot_id", "last_message_at"),
        CheckConstraint("channel IN ('api', 'widget')", name="channel"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    bot_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bots.id", ondelete="CASCADE"))
    api_key_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bot_api_keys.id", ondelete="SET NULL"))
    channel: Mapped[str] = mapped_column(String(20), default=ConversationChannel.API, server_default="api")
    # The client's own identifier for its end user (optional, opaque to us). Trusted: it comes from
    # the client's backend and is sent to tools as context.user_id. Never set for widget conversations.
    external_user_id: Mapped[str | None] = mapped_column(String(255))
    # Widget only: a random id the visitor's browser generated. Anyone can send any value, so it only
    # proves "same browser" (to continue a conversation), never who the visitor is.
    visitor_id: Mapped[str | None] = mapped_column(String(64))
    message_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


class Message(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="role"),
        Index("ix_messages_conversation_id_created_at", "conversation_id", "created_at"),
    )

    conversation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"))
    bot_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bots.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    # Assistant messages only: knowledge-base chunks used, provider/model, usage and timing.
    sources: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    provider: Mapped[str | None] = mapped_column(String(20))
    model: Mapped[str | None] = mapped_column(String(100))
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    finish_reason: Mapped[str | None] = mapped_column(String(30))  # e.g. "stop", "max_tokens", "refusal"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
