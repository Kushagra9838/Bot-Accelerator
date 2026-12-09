import json

import httpx
import pytest

from app.services import embeddings
from app.services.embeddings import EmbeddingError, GeminiEmbedder, OpenAIEmbedder

pytestmark = pytest.mark.anyio

KEY = "sk-secret-key-value"


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    async def instant(_):
        return None

    monkeypatch.setattr(embeddings.asyncio, "sleep", instant)


def vec(i: int) -> list[float]:
    return [float(i)] * 1536


def openai_handler(requests):
    def handle(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        requests.append((request, body))
        data = [{"index": i, "embedding": vec(i)} for i in range(len(body["input"]))]
        return httpx.Response(200, json={"data": list(reversed(data))})  # out of order on purpose

    return handle


async def test_openai_request_format_batching_and_order():
    requests = []
    embedder = OpenAIEmbedder(KEY, transport=httpx.MockTransport(openai_handler(requests)))
    docs = [("Warranty", f"text {i}") for i in range(150)]
    vectors = await embedder.embed_documents(docs)

    assert len(requests) == 2  # batches of 100
    request, body = requests[0]
    assert str(request.url) == "https://api.openai.com/v1/embeddings"
    assert request.headers["authorization"] == f"Bearer {KEY}"
    assert body["model"] == "text-embedding-3-small" and body["dimensions"] == 1536
    assert body["input"][0] == "Warranty\n\ntext 0"  # section + content
    assert vectors[0] == vec(0) and vectors[99] == vec(99) and vectors[100] == vec(0)


async def test_gemini_request_format_and_task_prefixes():
    requests = []

    def handle(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        requests.append((request, body))
        return httpx.Response(200, json={"embeddings": [{"values": vec(1)} for _ in body["requests"]]})

    embedder = GeminiEmbedder(KEY, transport=httpx.MockTransport(handle))
    await embedder.embed_documents([("Warranty", "3 years"), (None, "intro")])
    await embedder.embed_query("hybrid battery?")

    doc_request, doc_body = requests[0]
    assert str(doc_request.url).endswith("/models/gemini-embedding-2:batchEmbedContents")
    assert doc_request.headers["x-goog-api-key"] == KEY
    texts = [r["content"]["parts"][0]["text"] for r in doc_body["requests"]]
    assert texts == ["title: Warranty | text: 3 years", "title: none | text: intro"]
    assert doc_body["requests"][0]["output_dimensionality"] == 1536
    assert (
        requests[1][1]["requests"][0]["content"]["parts"][0]["text"]
        == "task: search result | query: hybrid battery?"
    )


async def test_rejected_key_gives_clear_error_without_leaking_key():
    embedder = OpenAIEmbedder(
        KEY, transport=httpx.MockTransport(lambda r: httpx.Response(401, json={"error": KEY}))
    )
    with pytest.raises(EmbeddingError) as exc:
        await embedder.embed_query("hi")
    assert "rejected the tenant's API key" in str(exc.value)
    assert KEY not in str(exc.value)


async def test_retries_rate_limits_then_succeeds():
    attempts = []

    def handle(request):
        attempts.append(1)
        if len(attempts) < 3:
            return httpx.Response(429)
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": vec(1)}]})

    embedder = OpenAIEmbedder(KEY, transport=httpx.MockTransport(handle))
    assert await embedder.embed_query("hi") == vec(1)
    assert len(attempts) == 3


async def test_gives_up_after_retries():
    embedder = OpenAIEmbedder(KEY, transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    with pytest.raises(EmbeddingError, match="HTTP 503"):
        await embedder.embed_query("hi")


async def test_network_failure():
    def boom(request):
        raise httpx.ConnectError("down")

    embedder = GeminiEmbedder(KEY, transport=httpx.MockTransport(boom))
    with pytest.raises(EmbeddingError, match="Couldn't reach Google Gemini"):
        await embedder.embed_query("hi")


def test_validate_vectors():
    embeddings.validate_vectors([vec(1)], 1)
    with pytest.raises(EmbeddingError):
        embeddings.validate_vectors([[1.0] * 10], 1)
    with pytest.raises(EmbeddingError):
        embeddings.validate_vectors([vec(1)], 2)
