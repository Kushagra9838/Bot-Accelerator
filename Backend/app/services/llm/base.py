"""Common interface for chat model providers.

Each provider client turns (system prompt, conversation, settings) into a reply, either
complete or as a stream of text deltas ending with a `ChatResult`. Errors surface as
`LLMError` with a message that is safe to show API clients and never contains the key.

With `tools`, the model may answer with tool calls instead of (or after some) text. The caller
runs them and calls again with the finished `ToolRound`s appended; each round replays the
provider's own output verbatim, so reasoning/thinking signatures survive between calls.
"""

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

Role = Literal["user", "assistant"]


@dataclass
class ChatTurn:
    role: Role
    content: str


@dataclass
class ChatSettings:
    model: str
    temperature: float
    max_tokens: int


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]  # JSON Schema for the arguments (type "object")


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any] | None  # None if the model sent arguments that aren't a JSON object


@dataclass
class ToolResult:
    call_id: str
    name: str
    content: str
    is_error: bool = False


@dataclass
class ToolRound:
    """One tool-use step of the current reply: the model's output in the provider's own format
    (replayed as-is) and the results of the calls it asked for."""

    output: Any
    results: list[ToolResult]


@dataclass
class ToolUse:
    specs: list[ToolSpec]
    rounds: list[ToolRound] = field(default_factory=list)
    allow_calls: bool = True  # False forces a text answer (tool budget used up)


@dataclass
class ChatResult:
    text: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    # Normalised: "stop", "max_tokens", "refusal", "tool_use" or "other"
    finish_reason: str = "stop"
    tool_calls: list[ToolCall] = field(default_factory=list)
    output: Any = None  # provider-native output, replayed in the next ToolRound


@dataclass
class TextDelta:
    text: str


StreamEvent = TextDelta | ChatResult


class LLMError(Exception):
    """A provider call failed. `status` is the HTTP status we return to the API client."""

    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.message = message
        self.status = status


class ChatClient(Protocol):
    async def complete(
        self, system: str, turns: list[ChatTurn], settings: ChatSettings, tools: ToolUse | None = None
    ) -> ChatResult: ...

    def stream(
        self, system: str, turns: list[ChatTurn], settings: ChatSettings, tools: ToolUse | None = None
    ) -> AsyncIterator[StreamEvent]: ...


def parse_arguments(raw: Any) -> dict[str, Any] | None:
    """Tool-call arguments as a dict; providers send either an object or a JSON string."""
    if isinstance(raw, dict):
        return raw
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except TypeError, ValueError:
        return None
    return value if isinstance(value, dict) else None


def merge_turns(turns: list[ChatTurn]) -> list[ChatTurn]:
    """Providers expect alternating roles starting with the user; merge consecutive same-role turns.

    (A user message whose reply failed leaves two user messages in a row in the history.)
    """
    merged: list[ChatTurn] = []
    for turn in turns:
        if merged and merged[-1].role == turn.role:
            merged[-1] = ChatTurn(turn.role, f"{merged[-1].content}\n\n{turn.content}")
        else:
            merged.append(ChatTurn(turn.role, turn.content))
    while merged and merged[0].role != "user":
        merged.pop(0)
    return merged
