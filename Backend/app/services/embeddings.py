"""Text embeddings via the tenant's own OpenAI or Gemini key.

Both providers are asked for 1536-dimension vectors so they share one pgvector column.
Each chunk records the model that embedded it (`model_id`), and search only compares
vectors from the same model: embeddings from different models aren't comparable.
"""

import asyncio
import logging
from typing import Protocol

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

EMBEDDING_DIMENSIONS = 1536
EMBEDDING_MODELS = {"openai": "text-embedding-3-small", "google": "gemini-embedding-2"}
PROVIDER_LABELS = {"openai": "OpenAI", "google": "Google Gemini"}
_BATCH_SIZE = 100
_RETRIES = 3
_TIMEOUT = httpx.Timeout(30.0, connect=10.0)


def model_id(provider: str) -> str:
    """Stored on each chunk, e.g. "openai:text-embedding-3-small@1536"."""
    return f"{provider}:{EMBEDDING_MODELS[provider]}@{EMBEDDING_DIMENSIONS}"


class EmbeddingError(Exception):
    """Embedding failed. The message is safe to show users and never contains the key."""


class Embedder(Protocol):
    async def embed_documents(self, docs: list[tuple[str | None, str]]) -> list[list[float]]:
        """Embeds (section, content) pairs."""
        ...

    async def embed_query(self, text: str) -> list[float]: ...


class _HttpEmbedder:
    provider: str

    def __init__(self, api_key: str, transport: httpx.AsyncBaseTransport | None = None):
        self._api_key = api_key
        self._transport = transport

    async def _post(self, url: str, json: dict, headers: dict) -> dict:
        label = PROVIDER_LABELS[self.provider]
        async with httpx.AsyncClient(timeout=_TIMEOUT, transport=self._transport) as client:
            for attempt in range(_RETRIES):
                try:
                    response = await client.post(url, json=json, headers=headers)
                except httpx.HTTPError as e:
                    if attempt == _RETRIES - 1:
                        raise EmbeddingError(f"Couldn't reach {label}. Try again later.") from e
                    await asyncio.sleep(2**attempt)
                    continue
                if response.status_code in (429, 500, 502, 503, 504) and attempt < _RETRIES - 1:
                    await asyncio.sleep(2**attempt)
                    continue
                if response.status_code in (401, 403):
                    raise EmbeddingError(
                        f"{label} rejected the tenant's API key. Check the key on the tenant page."
                    )
                if response.status_code == 429:
                    raise EmbeddingError(
                        f"{label} rate limit or quota reached for the tenant's key. Try again later."
                    )
                if response.is_error:
                    # Log status only: provider error bodies can echo request details.
                    logger.warning("%s embeddings request failed with HTTP %s", label, response.status_code)
                    raise EmbeddingError(f"{label} couldn't create embeddings (HTTP {response.status_code}).")
                return response.json()
        raise EmbeddingError(f"{label} couldn't create embeddings.")


class OpenAIEmbedder(_HttpEmbedder):
    provider = "openai"

    async def _embed(self, inputs: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for i in range(0, len(inputs), _BATCH_SIZE):
            batch = inputs[i : i + _BATCH_SIZE]
            data = await self._post(
                f"{settings.openai_base_url}/embeddings",
                json={
                    "model": EMBEDDING_MODELS["openai"],
                    "input": batch,
                    "dimensions": EMBEDDING_DIMENSIONS,
                },
                headers={"Authorization": f"Bearer {self._api_key}"},
            )
            items = sorted(data["data"], key=lambda item: item["index"])
            vectors.extend(item["embedding"] for item in items)
        return vectors

    async def embed_documents(self, docs: list[tuple[str | None, str]]) -> list[list[float]]:
        return await self._embed(
            [f"{section}\n\n{content}" if section else content for section, content in docs]
        )

    async def embed_query(self, text: str) -> list[float]:
        return (await self._embed([text]))[0]


class GeminiEmbedder(_HttpEmbedder):
    provider = "google"

    async def _embed(self, inputs: list[str]) -> list[list[float]]:
        model = EMBEDDING_MODELS["google"]
        vectors: list[list[float]] = []
        for i in range(0, len(inputs), _BATCH_SIZE):
            batch = inputs[i : i + _BATCH_SIZE]
            data = await self._post(
                f"{settings.gemini_base_url}/models/{model}:batchEmbedContents",
                json={
                    "requests": [
                        {
                            "model": f"models/{model}",
                            "content": {"parts": [{"text": text}]},
                            "output_dimensionality": EMBEDDING_DIMENSIONS,
                        }
                        for text in batch
                    ]
                },
                headers={"x-goog-api-key": self._api_key},
            )
            vectors.extend(item["values"] for item in data["embeddings"])
        return vectors

    # gemini-embedding-2 takes its task as a prompt prefix; queries and documents must use the matching pair.
    async def embed_documents(self, docs: list[tuple[str | None, str]]) -> list[list[float]]:
        return await self._embed(
            [f"title: {section or 'none'} | text: {content}" for section, content in docs]
        )

    async def embed_query(self, text: str) -> list[float]:
        return (await self._embed([f"task: search result | query: {text}"]))[0]


def get_embedder(provider: str, api_key: str) -> Embedder:
    """Factory for the provider's client. Tests replace this with a fake."""
    if provider == "openai":
        return OpenAIEmbedder(api_key)
    if provider == "google":
        return GeminiEmbedder(api_key)
    raise ValueError(f"Unsupported embedding provider: {provider}")


def validate_vectors(vectors: list[list[float]], expected: int) -> None:
    if len(vectors) != expected or any(len(v) != EMBEDDING_DIMENSIONS for v in vectors):
        raise EmbeddingError("The embeddings provider returned an unexpected response.")
