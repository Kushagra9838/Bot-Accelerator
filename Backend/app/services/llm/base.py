"""Common interface for chat model providers.

Each provider client turns (system prompt, conversation, settings) into a reply, either
complete or as a stream of text deltas ending with a `ChatResult`. Errors surface as
`LLMError` with a message that is safe to show API clients and never contains the key.
"""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Literal, Protocol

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
class ChatResult:
    text: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    # Normalised: "stop", "max_tokens", "refusal" or "other"
    finish_reason: str = "stop"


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
    async def complete(self, system: str, turns: list[ChatTurn], settings: ChatSettings) -> ChatResult: ...

    def stream(
        self, system: str, turns: list[ChatTurn], settings: ChatSettings
    ) -> AsyncIterator[StreamEvent]: ...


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
