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
    ToolCall,
    ToolUse,
    merge_turns,
    parse_arguments,
)
from app.services.llm.http_base import HttpChatBase

_RESPONSES_FINISH = {"max_output_tokens": "max_tokens", "content_filter": "refusal"}
_CHAT_FINISH = {"stop": "stop", "length": "max_tokens", "content_filter": "refusal", "tool_calls": "tool_use"}


def _replayable(item: dict) -> bool:
    # With store=false a reasoning item can only be sent back if it carries its encrypted content.
    return item.get("type") != "reasoning" or bool(item.get("encrypted_content"))


class OpenAIChatClient(HttpChatBase):
    """POST /v1/responses. Reasoning models reject temperature, older models reject reasoning;
    either is dropped automatically if the model complains."""

    label = "OpenAI"

    _OPTIONAL = ("temperature", "reasoning", "include")

    def _body(self, system: str, turns: list[ChatTurn], cfg: ChatSettings, tools: ToolUse | None) -> dict:
        body = {
            "model": cfg.model,
            "instructions": system,
            "input": [{"role": t.role, "content": t.content} for t in merge_turns(turns)],
            "max_output_tokens": cfg.max_tokens,
            "temperature": cfg.temperature,
            "reasoning": {"effort": "low"},
            "store": False,
        }
        if tools:
            body["tools"] = [
                {
                    "type": "function",
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters,
                    "strict": False,
                }
                for t in tools.specs
            ]
            if not tools.allow_calls:
                body["tool_choice"] = "none"
            # Stateless (store=false) tool use: reasoning must travel with the function calls.
            body["include"] = ["reasoning.encrypted_content"]
            for r in tools.rounds:
                body["input"] += [item for item in r.output if _replayable(item)]
                body["input"] += [
                    {"type": "function_call_output", "call_id": res.call_id, "output": res.content}
                    for res in r.results
                ]
        return body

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
        calls = [
            ToolCall(
                item.get("call_id") or "", item.get("name") or "", parse_arguments(item.get("arguments"))
            )
            for item in data.get("output") or []
            if item.get("type") == "function_call"
        ]
        usage = data.get("usage") or {}
        reason = (data.get("incomplete_details") or {}).get("reason")
        finish = "refusal" if refused else _RESPONSES_FINISH.get(reason or "", "stop")
        return ChatResult(
            text=text,
            input_tokens=usage.get("input_tokens"),
            output_tokens=usage.get("output_tokens"),
            finish_reason="tool_use" if calls and finish == "stop" else finish,
            tool_calls=calls,
            output=data.get("output") or [],
        )

    async def complete(
        self, system: str, turns: list[ChatTurn], cfg: ChatSettings, tools: ToolUse | None = None
    ) -> ChatResult:
        data = await self.post_json(
            self._url, self._body(system, turns, cfg, tools), self._headers, optional=self._OPTIONAL
        )
        return self._result(data)

    async def stream(
        self, system: str, turns: list[ChatTurn], cfg: ChatSettings, tools: ToolUse | None = None
    ) -> AsyncIterator[StreamEvent]:
        body = self._body(system, turns, cfg, tools) | {"stream": True}
        async for event in self.post_sse(self._url, body, self._headers, optional=self._OPTIONAL):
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

    def _body(self, system: str, turns: list[ChatTurn], cfg: ChatSettings, tools: ToolUse | None) -> dict:
        messages = [{"role": "system", "content": system}] + [
            {"role": t.role, "content": t.content} for t in merge_turns(turns)
        ]
        body = {
            "model": cfg.model,
            "messages": messages,
            "max_tokens": cfg.max_tokens,
            "temperature": cfg.temperature,
        }
        if tools:
            body["tools"] = [
                {
                    "type": "function",
                    "function": {"name": t.name, "description": t.description, "parameters": t.parameters},
                }
                for t in tools.specs
            ]
            if not tools.allow_calls:
                body["tool_choice"] = "none"
            for r in tools.rounds:
                messages.append(r.output)
                messages += [
                    {"role": "tool", "tool_call_id": res.call_id, "content": res.content} for res in r.results
                ]
        return body

    @staticmethod
    def _result(text: str, raw_calls: list[dict], finish: str, usage: dict) -> ChatResult:
        calls = [
            ToolCall(
                c.get("id") or "",
                (c.get("function") or {}).get("name") or "",
                parse_arguments((c.get("function") or {}).get("arguments")),
            )
            for c in raw_calls
        ]
        output = {"role": "assistant", "content": text or None}
        if raw_calls:
            output["tool_calls"] = raw_calls
        return ChatResult(
            text,
            usage.get("prompt_tokens"),
            usage.get("completion_tokens"),
            "tool_use" if calls and finish == "stop" else finish,
            tool_calls=calls,
            output=output,
        )

    @property
    def _url(self) -> str:
        return f"{settings.xai_base_url}/chat/completions"

    @property
    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._api_key}"}

    async def complete(
        self, system: str, turns: list[ChatTurn], cfg: ChatSettings, tools: ToolUse | None = None
    ) -> ChatResult:
        data = await self.post_json(
            self._url, self._body(system, turns, cfg, tools), self._headers, optional=("temperature",)
        )
        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        return self._result(
            message.get("content") or "",
            message.get("tool_calls") or [],
            _CHAT_FINISH.get(choice.get("finish_reason") or "", "other"),
            data.get("usage") or {},
        )

    async def stream(
        self, system: str, turns: list[ChatTurn], cfg: ChatSettings, tools: ToolUse | None = None
    ) -> AsyncIterator[StreamEvent]:
        body = self._body(system, turns, cfg, tools) | {
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        parts: list[str] = []
        calls: dict[int, dict] = {}  # tool calls arrive in pieces, keyed by index
        finish, usage = "stop", {}
        async for chunk in self.post_sse(self._url, body, self._headers, optional=("temperature",)):
            for choice in chunk.get("choices") or []:
                delta = choice.get("delta") or {}
                text = delta.get("content")
                if text:
                    parts.append(text)
                    yield TextDelta(text)
                for piece in delta.get("tool_calls") or []:
                    call = calls.setdefault(
                        piece.get("index", len(calls)),
                        {"id": "", "type": "function", "function": {"name": "", "arguments": ""}},
                    )
                    call["id"] = piece.get("id") or call["id"]
                    fn = piece.get("function") or {}
                    call["function"]["name"] += fn.get("name") or ""
                    call["function"]["arguments"] += fn.get("arguments") or ""
                if choice.get("finish_reason"):
                    finish = _CHAT_FINISH.get(choice["finish_reason"], "other")
            usage = chunk.get("usage") or usage
        yield self._result("".join(parts), [calls[i] for i in sorted(calls)], finish, usage)
