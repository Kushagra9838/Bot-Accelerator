"""Anthropic (Claude) via the official SDK, using the tenant's own key."""

import re
from collections.abc import AsyncIterator

import anthropic

from app.core.config import settings
from app.services.llm.base import (
    ChatResult,
    ChatSettings,
    ChatTurn,
    LLMError,
    StreamEvent,
    TextDelta,
    ToolCall,
    ToolUse,
    merge_turns,
)

# Claude 5-family models: sampling parameters are not accepted, thinking is adaptive, and
# effort controls depth. "low" suits chat. Refusals get Anthropic's server-side fallback.
_CLAUDE_5 = re.compile(r"^claude-(opus|sonnet|fable|mythos)-5")
_FALLBACK_BETA = "server-side-fallback-2026-07-01"
_STOP = {
    "end_turn": "stop",
    "stop_sequence": "stop",
    "max_tokens": "max_tokens",
    "refusal": "refusal",
    "tool_use": "tool_use",
}


def _finish(stop_reason: str | None) -> str:
    return _STOP.get(stop_reason or "", "other")


def _text(content) -> str:
    return "".join(block.text for block in content if block.type == "text")


def _result(message) -> ChatResult:
    return ChatResult(
        text=_text(message.content),
        input_tokens=message.usage.input_tokens,
        output_tokens=message.usage.output_tokens,
        finish_reason=_finish(message.stop_reason),
        tool_calls=[
            ToolCall(block.id, block.name, block.input if isinstance(block.input, dict) else None)
            for block in message.content
            if block.type == "tool_use"
        ],
        # Replayed as the assistant turn, thinking blocks (and their signatures) included.
        output=message.content,
    )


def _tool_params(tools: ToolUse) -> dict:
    params: dict = {
        "tools": [
            {"name": t.name, "description": t.description, "input_schema": t.parameters} for t in tools.specs
        ]
    }
    if not tools.allow_calls:
        params["tool_choice"] = {"type": "none"}
    return params


def _tool_messages(tools: ToolUse) -> list[dict]:
    messages: list[dict] = []
    for r in tools.rounds:
        messages.append({"role": "assistant", "content": r.output})
        messages.append(
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": res.call_id,
                        "content": res.content,
                        "is_error": res.is_error,
                    }
                    for res in r.results
                ],
            }
        )
    return messages


class AnthropicChatClient:
    def __init__(self, api_key: str):
        self._client = anthropic.AsyncAnthropic(
            api_key=api_key,
            base_url=settings.anthropic_base_url,
            timeout=settings.chat_request_timeout_seconds,
            max_retries=2,
        )

    def _request(
        self, system: str, turns: list[ChatTurn], cfg: ChatSettings, tools: ToolUse | None = None
    ) -> tuple[object, dict]:
        params = {
            "model": cfg.model,
            "max_tokens": cfg.max_tokens,
            "system": system,
            "messages": [{"role": t.role, "content": t.content} for t in merge_turns(turns)],
        }
        if tools:
            params |= _tool_params(tools)
            params["messages"] += _tool_messages(tools)
        if _CLAUDE_5.match(cfg.model):
            params |= {
                "betas": [_FALLBACK_BETA],
                "fallbacks": "default",
                "output_config": {"effort": "low"},
            }
            return self._client.beta.messages, params
        # Older models (e.g. Haiku 4.5) still accept temperature; the SDK no longer types it.
        return self._client.messages, params | {"extra_body": {"temperature": cfg.temperature}}

    async def complete(
        self, system: str, turns: list[ChatTurn], cfg: ChatSettings, tools: ToolUse | None = None
    ) -> ChatResult:
        resource, params = self._request(system, turns, cfg, tools)
        try:
            response = await resource.create(**params)
        except anthropic.APIError as e:
            raise _error(e) from e
        return _result(response)

    async def stream(
        self, system: str, turns: list[ChatTurn], cfg: ChatSettings, tools: ToolUse | None = None
    ) -> AsyncIterator[StreamEvent]:
        resource, params = self._request(system, turns, cfg, tools)
        try:
            async with resource.stream(**params) as stream:
                async for text in stream.text_stream:
                    yield TextDelta(text)
                final = await stream.get_final_message()
        except anthropic.APIError as e:
            raise _error(e) from e
        yield _result(final)


def _error(e: anthropic.APIError) -> LLMError:
    # Most specific first.
    if isinstance(e, (anthropic.AuthenticationError, anthropic.PermissionDeniedError)):
        return LLMError("Anthropic rejected the bot's API key.")
    if isinstance(e, anthropic.NotFoundError):
        return LLMError("Anthropic doesn't recognise the bot's model. Check the model name.")
    if isinstance(e, anthropic.RateLimitError):
        return LLMError("Anthropic rate limit or quota reached. Try again shortly.", status=503)
    if isinstance(e, anthropic.BadRequestError):
        return LLMError(f"Anthropic rejected the request: {e.message}")
    if isinstance(e, (anthropic.APITimeoutError, anthropic.APIConnectionError)):
        return LLMError("Couldn't reach Anthropic. Try again shortly.", status=503)
    return LLMError("Anthropic couldn't generate a reply. Try again shortly.", status=503)
