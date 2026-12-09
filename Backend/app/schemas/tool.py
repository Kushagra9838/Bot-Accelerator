import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# Lower snake_case: valid as a function name for every provider.
ToolName = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[a-z][a-z0-9_]{0,63}$")]
ToolDescription = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1_024)]
ToolUrl = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2_048)]
TimeoutSeconds = Annotated[int, Field(ge=1, le=30)]
UserId = Annotated[str, StringConstraints(max_length=255)]


def _empty_object_schema() -> dict[str, Any]:
    return {"type": "object", "properties": {}}


class ToolCreate(BaseModel):
    name: ToolName = Field(description="What the model calls, e.g. get_order_status")
    description: ToolDescription = Field(description="When and why the model should use this tool")
    input_schema: dict[str, Any] = Field(
        default_factory=_empty_object_schema, description='JSON Schema for the arguments ("type": "object")'
    )
    url: ToolUrl = Field(description="HTTPS endpoint on your backend; receives a signed POST")
    timeout_seconds: TimeoutSeconds = 10
    requires_user: bool = Field(True, description="Only offer this tool in conversations that have a user_id")
    enabled: bool = True


class ToolUpdate(BaseModel):
    """Partial update: omitted fields are left unchanged."""

    name: ToolName = None
    description: ToolDescription = None
    input_schema: dict[str, Any] = None
    url: ToolUrl = None
    timeout_seconds: TimeoutSeconds = None
    requires_user: bool = None
    enabled: bool = None


class ToolRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    bot_id: uuid.UUID
    name: str
    description: str
    input_schema: dict[str, Any]
    url: str
    timeout_seconds: int
    requires_user: bool
    enabled: bool
    created_at: datetime
    updated_at: datetime


class ToolWithSecret(ToolRead):
    signing_secret: str = Field(description="Shown only once. Store it on your server to verify requests.")


class ToolTestRequest(BaseModel):
    arguments: dict[str, Any] = Field(default_factory=dict)
    user_id: UserId | None = Field(None, description="Sent as context.user_id, like a real conversation")


class ToolTestResult(BaseModel):
    status: str  # ok | error | timeout | blocked | invalid_arguments
    http_status: int | None
    latency_ms: int | None
    is_error: bool
    content: str = Field(description="Exactly what the model would see")
    error: str | None


class ToolCallRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tool_id: uuid.UUID | None
    tool_name: str
    conversation_id: uuid.UUID
    message_id: uuid.UUID | None
    arguments: dict[str, Any] | None
    status: str
    http_status: int | None
    latency_ms: int | None
    response_bytes: int | None
    error: str | None
    created_at: datetime
