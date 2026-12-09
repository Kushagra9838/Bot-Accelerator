"""Google Gemini via generateContent / streamGenerateContent."""

import json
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
    ToolResult,
    ToolUse,
    merge_turns,
    parse_arguments,
)
from app.services.llm.http_base import HttpChatBase

# Dropped automatically (and the request retried) if a model rejects it.
_OPTIONAL = ("generationConfig.thinkingConfig",)
_FINISH = {"STOP": "stop", "MAX_TOKENS": "max_tokens", "SAFETY": "refusal", "PROHIBITED_CONTENT": "refusal"}


def _function_response(result: ToolResult, model_ids: set[str]) -> dict:
    # `response` must be a JSON object: pass objects through, wrap anything else.
    try:
        value = json.loads(result.content)
    except ValueError:
        value = result.content
    if result.is_error:
        response = {"error": value}
    else:
        response = value if isinstance(value, dict) else {"result": value}
    body = {"name": result.name, "response": response}
    if result.call_id in model_ids:  # echo the call id only when Gemini gave one
        body["id"] = result.call_id
    return {"functionResponse": body}


def _result(parts: list[dict], reason: str | None, usage: dict) -> ChatResult:
    calls = [
        ToolCall(
            fc.get("id") or f"call_{i}",
            fc.get("name") or "",
            parse_arguments(fc.get("args")),
        )
        for i, fc in enumerate(p["functionCall"] for p in parts if "functionCall" in p)
    ]
    finish = _FINISH.get(reason or "STOP", "other")
    return ChatResult(
        "".join(p.get("text", "") for p in parts if not p.get("thought")),
        usage.get("promptTokenCount"),
        usage.get("candidatesTokenCount"),
        "tool_use" if calls and finish == "stop" else finish,
        tool_calls=calls,
        output=parts,  # thought signatures on functionCall parts must be sent back
    )


class GeminiChatClient(HttpChatBase):
    label = "Google Gemini"

    def _body(self, system: str, turns: list[ChatTurn], cfg: ChatSettings, tools: ToolUse | None) -> dict:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [
                {"role": "model" if t.role == "assistant" else "user", "parts": [{"text": t.content}]}
                for t in merge_turns(turns)
            ],
            "generationConfig": {
                "temperature": cfg.temperature,
                "maxOutputTokens": cfg.max_tokens,
                # Chat replies don't need deep reasoning; less thinking means a much faster reply.
                "thinkingConfig": {"thinkingLevel": "low"},
            },
        }
        if tools:
            body["tools"] = [
                {
                    "functionDeclarations": [
                        {"name": t.name, "description": t.description, "parametersJsonSchema": t.parameters}
                        for t in tools.specs
                    ]
                }
            ]
            if not tools.allow_calls:
                body["toolConfig"] = {"functionCallingConfig": {"mode": "NONE"}}
            for r in tools.rounds:
                model_ids = {p["functionCall"].get("id") for p in r.output if "functionCall" in p}
                body["contents"].append({"role": "model", "parts": r.output})
                body["contents"].append(
                    {"role": "user", "parts": [_function_response(res, model_ids) for res in r.results]}
                )
        return body

    def _url(self, model: str, method: str) -> str:
        return f"{settings.gemini_base_url}/models/{model}:{method}"

    @property
    def _headers(self) -> dict:
        return {"x-goog-api-key": self._api_key}

    @staticmethod
    def _parse(data: dict) -> tuple[list[dict], str | None, dict]:
        candidate = (data.get("candidates") or [{}])[0]
        parts = (candidate.get("content") or {}).get("parts") or []
        return parts, candidate.get("finishReason"), data.get("usageMetadata") or {}

    async def complete(
        self, system: str, turns: list[ChatTurn], cfg: ChatSettings, tools: ToolUse | None = None
    ) -> ChatResult:
        data = await self.post_json(
            self._url(cfg.model, "generateContent"),
            self._body(system, turns, cfg, tools),
            self._headers,
            optional=_OPTIONAL,
        )
        if (data.get("promptFeedback") or {}).get("blockReason"):
            return ChatResult("", finish_reason="refusal")
        return _result(*self._parse(data))

    async def stream(
        self, system: str, turns: list[ChatTurn], cfg: ChatSettings, tools: ToolUse | None = None
    ) -> AsyncIterator[StreamEvent]:
        url = self._url(cfg.model, "streamGenerateContent") + "?alt=sse"
        parts: list[dict] = []
        reason, usage = None, {}
        async for chunk in self.post_sse(
            url, self._body(system, turns, cfg, tools), self._headers, optional=_OPTIONAL
        ):
            if (chunk.get("promptFeedback") or {}).get("blockReason"):
                yield ChatResult("", finish_reason="refusal")
                return
            if "error" in chunk:
                raise LLMError("Google Gemini couldn't generate a reply. Try again shortly.", status=503)
            chunk_parts, chunk_reason, chunk_usage = self._parse(chunk)
            for part in chunk_parts:
                parts.append(part)
                if part.get("text") and not part.get("thought"):  # skip thinking summaries
                    yield TextDelta(part["text"])
            reason = chunk_reason or reason
            usage = chunk_usage or usage
        yield _result(parts, reason, usage)
