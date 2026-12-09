"""OpenAI via the Responses API, and xAI (Grok) via its OpenAI-compatible Chat Completions API."""

from collections.abc import AsyncIterator

from app.core.config import settings
from app.services.llm.base import (
    ChatResult,
    ChatSettings,
    ChatTurn,
    LLMError,
    StreamEvent,
    TextDelta,
    merge_turns,
)
from app.services.llm.http_base import HttpChatBase

_RESPONSES_FINISH = {"max_output_tokens": "max_tokens", "content_filter": "refusal"}
_CHAT_FINISH = {"stop": "stop", "length": "max_tokens", "content_filter": "refusal"}


class OpenAIChatClient(HttpChatBase):
    """POST /v1/responses. Reasoning models reject temperature, older models reject reasoning;
    either is dropped automatically if the model complains."""

    label = "OpenAI"

    def _body(self, system: str, turns: list[ChatTurn], cfg: ChatSettings) -> dict:
        return {
            "model": cfg.model,
            "instructions": system,
            "input": [{"role": t.role, "content": t.content} for t in merge_turns(turns)],
            "max_output_tokens": cfg.max_tokens,
            "temperature": cfg.temperature,
            "reasoning": {"effort": "low"},
            "store": False,
        }

    @property
    def _url(self) -> str:
        return f"{settings.openai_base_url}/responses"

    @property
    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._api_key}"}

    @staticmethod
    def _result(data: dict) -> ChatResult:
        text = "".join(
            part.get("text", "")
            for item in data.get("output") or []
            if item.get("type") == "message"
            for part in item.get("content") or []
            if part.get("type") == "output_text"
        )
        refused = any(
            part.get("type") == "refusal"
            for item in data.get("output") or []
            for part in (item.get("content") or [])
            if isinstance(part, dict)
        )
        usage = data.get("usage") or {}
        reason = (data.get("incomplete_details") or {}).get("reason")
        return ChatResult(
            text=text,
            input_tokens=usage.get("input_tokens"),
            output_tokens=usage.get("output_tokens"),
            finish_reason="refusal" if refused else _RESPONSES_FINISH.get(reason or "", "stop"),
        )

    async def complete(self, system: str, turns: list[ChatTurn], cfg: ChatSettings) -> ChatResult:
        data = await self.post_json(
            self._url, self._body(system, turns, cfg), self._headers, optional=("temperature", "reasoning")
        )
        return self._result(data)

    async def stream(
        self, system: str, turns: list[ChatTurn], cfg: ChatSettings
    ) -> AsyncIterator[StreamEvent]:
        body = self._body(system, turns, cfg) | {"stream": True}
        async for event in self.post_sse(
            self._url, body, self._headers, optional=("temperature", "reasoning")
        ):
            kind = event.get("type")
            if kind == "response.output_text.delta":
                yield TextDelta(event.get("delta", ""))
            elif kind in ("response.completed", "response.incomplete"):
                yield self._result(event.get("response") or {})
                return
            elif kind in ("response.failed", "error"):
                raise LLMError("OpenAI couldn't generate a reply. Try again shortly.", status=503)


class XAIChatClient(HttpChatBase):
    """POST /v1/chat/completions on api.x.ai (OpenAI-compatible)."""

    label = "xAI"

    def _body(self, system: str, turns: list[ChatTurn], cfg: ChatSettings) -> dict:
        messages = [{"role": "system", "content": system}] + [
            {"role": t.role, "content": t.content} for t in merge_turns(turns)
        ]
        return {
            "model": cfg.model,
            "messages": messages,
            "max_tokens": cfg.max_tokens,
            "temperature": cfg.temperature,
        }

    @property
    def _url(self) -> str:
        return f"{settings.xai_base_url}/chat/completions"

    @property
    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._api_key}"}

    async def complete(self, system: str, turns: list[ChatTurn], cfg: ChatSettings) -> ChatResult:
        data = await self.post_json(
            self._url, self._body(system, turns, cfg), self._headers, optional=("temperature",)
        )
        choice = (data.get("choices") or [{}])[0]
        usage = data.get("usage") or {}
        return ChatResult(
            text=(choice.get("message") or {}).get("content") or "",
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
            finish_reason=_CHAT_FINISH.get(choice.get("finish_reason") or "", "other"),
        )

    async def stream(
        self, system: str, turns: list[ChatTurn], cfg: ChatSettings
    ) -> AsyncIterator[StreamEvent]:
        body = self._body(system, turns, cfg) | {"stream": True, "stream_options": {"include_usage": True}}
        parts: list[str] = []
        finish, usage = "stop", {}
        async for chunk in self.post_sse(self._url, body, self._headers, optional=("temperature",)):
            for choice in chunk.get("choices") or []:
                text = (choice.get("delta") or {}).get("content")
                if text:
                    parts.append(text)
                    yield TextDelta(text)
                if choice.get("finish_reason"):
                    finish = _CHAT_FINISH.get(choice["finish_reason"], "other")
            usage = chunk.get("usage") or usage
        yield ChatResult("".join(parts), usage.get("prompt_tokens"), usage.get("completion_tokens"), finish)
