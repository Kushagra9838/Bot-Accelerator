"""Shared plumbing for providers called over raw HTTP (OpenAI, Gemini, xAI)."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator

import httpx

from app.core.config import settings
from app.services.llm.base import LLMError

logger = logging.getLogger(__name__)
_RETRYABLE = {429, 500, 502, 503, 504}


class HttpChatBase:
    label: str

    def __init__(self, api_key: str, transport: httpx.AsyncBaseTransport | None = None):
        self._api_key = api_key
        self._transport = transport

    def _client(self) -> httpx.AsyncClient:
        timeout = httpx.Timeout(settings.chat_request_timeout_seconds, connect=10.0)
        return httpx.AsyncClient(timeout=timeout, transport=self._transport)

    def _error(self, response: httpx.Response) -> LLMError:
        status = response.status_code
        if status in (401, 403):
            return LLMError(f"{self.label} rejected the bot's API key.")
        if status == 404:
            return LLMError(f"{self.label} doesn't recognise the bot's model. Check the model name.")
        if status == 429:
            return LLMError(f"{self.label} rate limit or quota reached. Try again shortly.", status=503)
        if status == 400:
            return LLMError(f"{self.label} rejected the request: {_provider_message(response)}")
        logger.warning("%s chat request failed with HTTP %s", self.label, status)
        return LLMError(
            f"{self.label} couldn't generate a reply (HTTP {status}). Try again shortly.", status=503
        )

    async def post_json(self, url: str, body: dict, headers: dict, optional: tuple[str, ...] = ()) -> dict:
        """POST with retries; on a 400 naming an optional parameter, retry once without it."""
        async with self._client() as client:
            body = dict(body)
            for attempt in range(4):
                try:
                    response = await client.post(url, json=body, headers=headers)
                except httpx.HTTPError as e:
                    if attempt >= 2:
                        raise LLMError(f"Couldn't reach {self.label}. Try again shortly.", status=503) from e
                    await asyncio.sleep(2**attempt)
                    continue
                if response.status_code in _RETRYABLE and attempt < 2:
                    await asyncio.sleep(2**attempt)
                    continue
                dropped = _droppable(response, body, optional)
                if dropped:
                    body = _without(body, dropped)
                    continue
                if response.is_error:
                    raise self._error(response)
                return response.json()
        raise LLMError(f"{self.label} couldn't generate a reply. Try again shortly.", status=503)

    async def post_sse(
        self, url: str, body: dict, headers: dict, optional: tuple[str, ...] = ()
    ) -> AsyncIterator[dict]:
        """Streams `data:` JSON payloads from a Server-Sent Events response.

        Retries rate limits, temporary provider errors and connection failures, but only before
        anything has been streamed: once text reached the client, a retry would duplicate it.
        """
        async with self._client() as client:
            body = dict(body)
            failures = 0
            for _ in range(len(optional) + 4):
                streamed = False
                try:
                    async with client.stream("POST", url, json=body, headers=headers) as response:
                        if response.is_error:
                            await response.aread()
                            if response.status_code in _RETRYABLE and failures < 2:
                                failures += 1
                                await asyncio.sleep(2**failures)
                                continue
                            dropped = _droppable(response, body, optional)
                            if dropped:
                                body = _without(body, dropped)
                                continue
                            raise self._error(response)
                        async for line in response.aiter_lines():
                            if not line.startswith("data:"):
                                continue
                            payload = line[5:].strip()
                            if not payload or payload == "[DONE]":
                                continue
                            streamed = True
                            yield json.loads(payload)
                        return
                except httpx.HTTPError as e:
                    if streamed or failures >= 2:
                        raise LLMError(f"Couldn't reach {self.label}. Try again shortly.", status=503) from e
                    failures += 1
                    await asyncio.sleep(2**failures)
            raise LLMError(f"{self.label} couldn't generate a reply. Try again shortly.", status=503)


def _provider_message(response: httpx.Response) -> str:
    try:
        data = response.json()
    except ValueError:
        return "invalid request"
    error = data.get("error") if isinstance(data, dict) else None
    if isinstance(error, dict):
        return str(error.get("message") or "invalid request")[:300]
    if isinstance(error, str):
        return error[:300]
    return "invalid request"


def _has(body: dict, path: str) -> bool:
    node = body
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return True


def _without(body: dict, path: str) -> dict:
    """Copy of body without the (possibly nested, dot-separated) key."""
    head, _, rest = path.partition(".")
    copy = dict(body)
    if rest:
        copy[head] = _without(copy[head], rest)
    else:
        copy.pop(head, None)
    return copy


def _droppable(response: httpx.Response, body: dict, optional: tuple[str, ...]) -> str | None:
    """Optional parameter a 400 complains about (e.g. a model that rejects temperature).

    Matches on the parameter's last path segment, e.g. "thinkingConfig" -> "thinking".
    """
    if response.status_code != 400:
        return None
    message = _provider_message(response).lower()
    for path in optional:
        keyword = path.rsplit(".", 1)[-1].lower().removesuffix("config")
        if _has(body, path) and keyword in message:
            return path
    return None
