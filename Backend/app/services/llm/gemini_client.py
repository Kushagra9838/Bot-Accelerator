"""Google Gemini via generateContent / streamGenerateContent."""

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

# Dropped automatically (and the request retried) if a model rejects it.
_OPTIONAL = ("generationConfig.thinkingConfig",)
_FINISH = {"STOP": "stop", "MAX_TOKENS": "max_tokens", "SAFETY": "refusal", "PROHIBITED_CONTENT": "refusal"}


class GeminiChatClient(HttpChatBase):
    label = "Google Gemini"

    def _body(self, system: str, turns: list[ChatTurn], cfg: ChatSettings) -> dict:
        return {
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

    def _url(self, model: str, method: str) -> str:
        return f"{settings.gemini_base_url}/models/{model}:{method}"

    @property
    def _headers(self) -> dict:
        return {"x-goog-api-key": self._api_key}

    @staticmethod
    def _parse(data: dict) -> tuple[str, str | None, dict]:
        candidate = (data.get("candidates") or [{}])[0]
        text = "".join(
            part.get("text", "")
            for part in (candidate.get("content") or {}).get("parts") or []
            if not part.get("thought")  # skip thinking summaries
        )
        return text, candidate.get("finishReason"), data.get("usageMetadata") or {}

    async def complete(self, system: str, turns: list[ChatTurn], cfg: ChatSettings) -> ChatResult:
        data = await self.post_json(
            self._url(cfg.model, "generateContent"),
            self._body(system, turns, cfg),
            self._headers,
            optional=_OPTIONAL,
        )
        if (data.get("promptFeedback") or {}).get("blockReason"):
            return ChatResult("", finish_reason="refusal")
        text, reason, usage = self._parse(data)
        return ChatResult(
            text,
            usage.get("promptTokenCount"),
            usage.get("candidatesTokenCount"),
            _FINISH.get(reason or "STOP", "other"),
        )

    async def stream(
        self, system: str, turns: list[ChatTurn], cfg: ChatSettings
    ) -> AsyncIterator[StreamEvent]:
        url = self._url(cfg.model, "streamGenerateContent") + "?alt=sse"
        parts: list[str] = []
        reason, usage = None, {}
        async for chunk in self.post_sse(
            url, self._body(system, turns, cfg), self._headers, optional=_OPTIONAL
        ):
            if (chunk.get("promptFeedback") or {}).get("blockReason"):
                yield ChatResult("", finish_reason="refusal")
                return
            if "error" in chunk:
                raise LLMError("Google Gemini couldn't generate a reply. Try again shortly.", status=503)
            text, chunk_reason, chunk_usage = self._parse(chunk)
            if text:
                parts.append(text)
                yield TextDelta(text)
            reason = chunk_reason or reason
            usage = chunk_usage or usage
        yield ChatResult(
            "".join(parts),
            usage.get("promptTokenCount"),
            usage.get("candidatesTokenCount"),
            _FINISH.get(reason or "STOP", "other"),
        )
