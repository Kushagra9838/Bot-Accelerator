import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.core.config import settings


class ChatRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    conversation_id: uuid.UUID | None = Field(None, description="Omit to start a new conversation")
    user_id: Annotated[str, StringConstraints(max_length=255)] | None = Field(
        None,
        description=(
            "Your identifier for the end user. Send it with every message: a conversation can only be "
            "continued with the user_id it was started with. Tools receive it as context.user_id."
        ),
    )
    stream: bool = Field(False, description="true = Server-Sent Events, false = one JSON response")

    @field_validator("message")
    @classmethod
    def _limit(cls, value: str) -> str:
        if len(value) > settings.chat_max_message_chars:
            raise ValueError(f"message must be at most {settings.chat_max_message_chars} characters")
        return value


# A random id the widget generates and keeps in the visitor's browser (e.g. crypto.randomUUID()).
VisitorId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{16,64}$")]


class WidgetChatRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    conversation_id: uuid.UUID | None = Field(None, description="Omit to start a new conversation")
    visitor_id: VisitorId = Field(
        description="The browser's random visitor id; continues its own conversations"
    )

    @field_validator("message")
    @classmethod
    def _limit(cls, value: str) -> str:
        if len(value) > settings.chat_max_message_chars:
            raise ValueError(f"message must be at most {settings.chat_max_message_chars} characters")
        return value


class Usage(BaseModel):
    input_tokens: int | None
    output_tokens: int | None


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    answer: str
    sources: list[dict[str, Any]]
    finish_reason: str
    usage: Usage


class WidgetConfig(BaseModel):
    """How the bot's chat widget should look, as set in the admin console's Widget tab."""

    bot_name: str
    display_name: str  # falls back to the bot name
    welcome_message: str
    primary_color: str
    avatar_url: str | None
    position: str  # "bottom-right" | "bottom-left"
    active: bool  # false when the bot is inactive or the account suspended: hide the widget


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: str
    sources: list[dict[str, Any]] | None
    created_at: datetime


class ApiKeyCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class ApiKeyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    key_prefix: str
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None


class ApiKeyCreated(ApiKeyRead):
    key: str = Field(description="Shown only once. Store it securely.")
