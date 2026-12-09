import uuid

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import DocumentChunk
from app.services.documents import process_document

pytestmark = pytest.mark.anyio

TENANTS = f"{settings.api_v1_prefix}/admin/tenants"
KB = b"""# Warranty

## Hybrid battery

The hybrid battery warranty is 10 years or 150,000 miles.

## Powertrain

Powertrain coverage is 5 years or 60,000 miles.

# Test drives

Book a test drive online or call the sales team. Bring a driver licence.

# Financing

Financing terms run from 24 to 84 months with credit approval.
"""


@pytest.fixture
async def tenant(client, auth_headers):
    return (
        await client.post(TENANTS, json={"name": f"Search {uuid.uuid4().hex[:6]}"}, headers=auth_headers)
    ).json()


async def add_key(client, auth_headers, tenant, provider):
    await client.put(
        f"{TENANTS}/{tenant['id']}/provider-keys/{provider}",
        json={"api_key": f"sk-{provider}-0000"},
        headers=auth_headers,
    )


async def make_bot(client, auth_headers, tenant, **rag):
    body = (
        {"name": "Search bot", "status": "inactive", "config": {"rag": rag}}
        if rag
        else {"name": "Search bot", "status": "inactive"}
    )
    return (await client.post(f"{TENANTS}/{tenant['id']}/bots", json=body, headers=auth_headers)).json()


async def upload_and_process(client, auth_headers, bot, name="kb.md", data=KB):
    url = f"{TENANTS}/{bot['tenant_id']}/bots/{bot['id']}/documents"
    doc = (await client.post(url, files={"file": (name, data)}, headers=auth_headers)).json()
    async with SessionLocal() as db:
        await process_document(db, uuid.UUID(doc["id"]))
    return (await client.get(f"{url}/{doc['id']}", headers=auth_headers)).json()


def search_url(bot):
    return f"{TENANTS}/{bot['tenant_id']}/bots/{bot['id']}/search"


async def test_chunks_are_embedded_with_tenant_key(client, auth_headers, tenant, queue, fake_embeddings):
    await add_key(client, auth_headers, tenant, "openai")
    bot = await make_bot(client, auth_headers, tenant)
    doc = await upload_and_process(client, auth_headers, bot)
    assert doc["status"] == "ready"
    assert fake_embeddings == [("openai", "sk-openai-0000")]  # decrypted tenant key was used
    async with SessionLocal() as db:
        chunks = list(
            await db.scalars(select(DocumentChunk).where(DocumentChunk.document_id == uuid.UUID(doc["id"])))
        )
    assert chunks and all(c.embedding is not None and len(c.embedding) == 1536 for c in chunks)
    assert {c.embedding_model for c in chunks} == {"openai:text-embedding-3-small@1536"}


async def test_missing_key_fails_but_keeps_text(client, auth_headers, tenant, queue, fake_embeddings):
    bot = await make_bot(client, auth_headers, tenant)
    doc = await upload_and_process(client, auth_headers, bot)
    assert doc["status"] == "failed" and "no OpenAI API key" in doc["error"]
    assert doc["chunk_count"] > 0  # extracted text kept for "View text"
    chunks = await client.get(
        f"{TENANTS}/{bot['tenant_id']}/bots/{bot['id']}/documents/{doc['id']}/chunks", headers=auth_headers
    )
    assert chunks.json()["total"] == doc["chunk_count"]


async def test_search_ranks_relevant_chunk_first(client, auth_headers, tenant, queue, fake_embeddings):
    await add_key(client, auth_headers, tenant, "openai")
    bot = await make_bot(client, auth_headers, tenant)
    await upload_and_process(client, auth_headers, bot)

    r = await client.post(
        search_url(bot), json={"query": "how long is the hybrid battery warranty"}, headers=auth_headers
    )
    assert r.status_code == 200
    body = r.json()
    assert body["embedding_model"] == "openai:text-embedding-3-small@1536"
    top = body["results"][0]
    assert top["section"] == "Warranty > Hybrid battery" and top["filename"] == "kb.md"
    sims = [h["similarity"] for h in body["results"]]
    assert sims == sorted(sims, reverse=True) and 0 < sims[0] <= 1


async def test_top_k_and_min_similarity(client, auth_headers, tenant, queue, fake_embeddings):
    await add_key(client, auth_headers, tenant, "openai")
    bot = await make_bot(client, auth_headers, tenant, top_k=2)
    await upload_and_process(client, auth_headers, bot)

    r = await client.post(search_url(bot), json={"query": "test drive licence"}, headers=auth_headers)
    assert len(r.json()["results"]) == 2 and r.json()["top_k"] == 2  # bot's saved setting

    r = await client.post(
        search_url(bot), json={"query": "test drive licence", "top_k": 10}, headers=auth_headers
    )
    assert len(r.json()["results"]) == 4  # override; only 4 chunks exist

    r = await client.post(
        search_url(bot),
        json={"query": "test drive licence", "top_k": 10, "min_similarity": 0.99},
        headers=auth_headers,
    )
    assert r.json()["results"] == []


async def test_search_requires_key(client, auth_headers, tenant):
    bot = await make_bot(client, auth_headers, tenant)
    r = await client.post(search_url(bot), json={"query": "hi"}, headers=auth_headers)
    assert r.status_code == 409 and "OpenAI API key" in r.json()["detail"]


async def test_search_provider_error_is_502(client, auth_headers, tenant, monkeypatch):
    from app.services import embeddings

    class Failing:
        async def embed_query(self, text):
            raise embeddings.EmbeddingError(
                "OpenAI rejected the tenant's API key. Check the key on the tenant page."
            )

    monkeypatch.setattr(embeddings, "get_embedder", lambda provider, key: Failing())
    await add_key(client, auth_headers, tenant, "openai")
    bot = await make_bot(client, auth_headers, tenant)
    r = await client.post(search_url(bot), json={"query": "hi"}, headers=auth_headers)
    assert r.status_code == 502 and "rejected" in r.json()["detail"]


async def test_switching_provider_requeues_and_isolates_models(
    client, auth_headers, tenant, queue, fake_embeddings
):
    await add_key(client, auth_headers, tenant, "openai")
    await add_key(client, auth_headers, tenant, "google")
    bot = await make_bot(client, auth_headers, tenant)
    doc = await upload_and_process(client, auth_headers, bot)
    queue.jobs.clear()

    r = await client.patch(
        f"{TENANTS}/{tenant['id']}/bots/{bot['id']}",
        json={"config": {"rag": {"embedding_provider": "google"}}},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert queue.jobs == [("process_document", (doc["id"],))]

    # Until reprocessed, the old OpenAI vectors must not be compared with Gemini query vectors.
    r = await client.post(search_url(bot), json={"query": "hybrid battery warranty"}, headers=auth_headers)
    assert r.json()["embedding_model"] == "google:gemini-embedding-2@1536" and r.json()["results"] == []

    async with SessionLocal() as db:
        await process_document(db, uuid.UUID(doc["id"]))
    r = await client.post(search_url(bot), json={"query": "hybrid battery warranty"}, headers=auth_headers)
    assert r.json()["results"][0]["section"] == "Warranty > Hybrid battery"


async def test_unchanged_provider_does_not_requeue(client, auth_headers, tenant, queue, fake_embeddings):
    await add_key(client, auth_headers, tenant, "openai")
    bot = await make_bot(client, auth_headers, tenant)
    await upload_and_process(client, auth_headers, bot)
    queue.jobs.clear()
    await client.patch(
        f"{TENANTS}/{tenant['id']}/bots/{bot['id']}",
        json={"config": {"rag": {"top_k": 3}}},
        headers=auth_headers,
    )
    assert queue.jobs == []
