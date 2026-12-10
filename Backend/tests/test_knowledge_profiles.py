import uuid

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import DocumentChunk
from app.services.documents import process_document
from app.services.retrieval import keyword_query

pytestmark = pytest.mark.anyio

TENANTS = f"{settings.api_v1_prefix}/admin/tenants"
CATALOG = b"""# Inventory

LT2611 | 2027 Corolla Hybrid SE | Blueprint | $27,350 | In stock

LT2622 | 2027 RAV4 Hybrid XLE AWD | Cavalry Blue | $36,400 | In stock

# Service

Express oil change takes under 45 minutes, no appointment needed.
"""
MANUAL = b"\n\n".join(f"Step {i}: ".encode() + b"detail " * 30 for i in range(1, 9))


@pytest.fixture
async def tenant(client, auth_headers, tenant_login):
    tenant = (
        await client.post(TENANTS, json={"name": f"KP {uuid.uuid4().hex[:6]}"}, headers=auth_headers)
    ).json()
    await client.put(
        f"{TENANTS}/{tenant['id']}/provider-keys/openai",
        json={"api_key": "sk-openai-0000"},
        headers=await tenant_login(tenant["id"]),
    )
    return tenant


async def make_bot(client, auth_headers, tenant, **rag):
    body = {"name": "KP bot", "status": "inactive", "config": {"rag": rag}}
    return (await client.post(f"{TENANTS}/{tenant['id']}/bots", json=body, headers=auth_headers)).json()


async def upload(client, auth_headers, bot, name, data):
    url = f"{TENANTS}/{bot['tenant_id']}/bots/{bot['id']}/documents"
    doc = (await client.post(url, files={"file": (name, data)}, headers=auth_headers)).json()
    async with SessionLocal() as db:
        await process_document(db, uuid.UUID(doc["id"]))
    return doc


async def search(client, auth_headers, bot, query, **overrides):
    url = f"{TENANTS}/{bot['tenant_id']}/bots/{bot['id']}/search"
    return (await client.post(url, json={"query": query, **overrides}, headers=auth_headers)).json()


async def test_profiles_endpoint(client, auth_headers):
    r = await client.get(f"{settings.api_v1_prefix}/admin/knowledge-profiles", headers=auth_headers)
    profiles = {p["id"]: p for p in r.json()}
    assert set(profiles) == {"general", "faq", "catalog", "manuals"}
    assert profiles["catalog"]["settings"]["hybrid_search"] is True
    assert profiles["manuals"]["settings"]["context_window"] == 1
    assert (await client.get(f"{settings.api_v1_prefix}/admin/knowledge-profiles")).status_code == 401


async def test_profile_settings_are_validated(client, auth_headers, tenant):
    r = await client.post(
        f"{TENANTS}/{tenant['id']}/bots",
        json={
            "name": "Bad",
            "status": "inactive",
            "config": {"rag": {"chunk_size": 400, "chunk_overlap": 300}},
        },
        headers=auth_headers,
    )
    assert r.status_code == 422
    r = await client.post(
        f"{TENANTS}/{tenant['id']}/bots",
        json={"name": "Bad", "status": "inactive", "config": {"rag": {"profile": "legal"}}},
        headers=auth_headers,
    )
    assert r.status_code == 422


async def test_chunk_size_comes_from_bot_settings(client, auth_headers, tenant, queue, fake_embeddings):
    small = await make_bot(client, auth_headers, tenant, chunk_size=300, chunk_overlap=50)
    large = await make_bot(client, auth_headers, tenant, chunk_size=3000, chunk_overlap=200)
    await upload(client, auth_headers, small, "m.txt", MANUAL)
    await upload(client, auth_headers, large, "m.txt", MANUAL)
    async with SessionLocal() as db:
        counts = {}
        for bot in (small, large):
            rows = list(
                await db.scalars(select(DocumentChunk).where(DocumentChunk.bot_id == uuid.UUID(bot["id"])))
            )
            counts[bot["id"]] = (len(rows), max(len(r.content) for r in rows))
    assert counts[small["id"]][0] > counts[large["id"]][0]
    assert counts[small["id"]][1] <= 300


async def test_changing_chunk_size_reprocesses(client, auth_headers, tenant, queue, fake_embeddings):
    bot = await make_bot(client, auth_headers, tenant)
    doc = await upload(client, auth_headers, bot, "m.txt", MANUAL)
    queue.jobs.clear()
    url = f"{TENANTS}/{tenant['id']}/bots/{bot['id']}"
    await client.patch(
        url, json={"config": {"rag": {"top_k": 7, "hybrid_search": True}}}, headers=auth_headers
    )
    assert queue.jobs == []  # search-only settings don't reprocess
    await client.patch(
        url, json={"config": {"rag": {"profile": "faq", "chunk_size": 600}}}, headers=auth_headers
    )
    assert queue.jobs == [("process_document", (doc["id"],))]


def test_keyword_query_drops_common_words():
    assert keyword_query("Do you have the RAV4 XLE in stock? LT2622") == "rav4 | xle | stock | lt2622"
    assert keyword_query("what is it?") is None


async def test_hybrid_keeps_exact_keyword_matches(client, auth_headers, tenant, queue, fake_embeddings):
    plain = await make_bot(client, auth_headers, tenant, hybrid_search=False)
    hybrid = await make_bot(client, auth_headers, tenant, hybrid_search=True)
    for bot in (plain, hybrid):
        await upload(client, auth_headers, bot, "inventory.md", CATALOG)

    # A strict threshold filters out everything semantically...
    r = await search(client, auth_headers, plain, "Is LT2622 available?", min_similarity=0.95)
    assert r["hybrid"] is False and r["results"] == []
    # ...but hybrid search still returns the chunk containing the exact stock number.
    r = await search(client, auth_headers, hybrid, "Is LT2622 available?", min_similarity=0.95)
    assert r["hybrid"] is True
    assert [(h["keyword_match"], h["exact_match"]) for h in r["results"]] == [(True, True)]
    assert "LT2622" in r["results"][0]["content"]


async def test_hybrid_ranks_keyword_and_vector_agreement_first(
    client, auth_headers, tenant, queue, fake_embeddings
):
    bot = await make_bot(client, auth_headers, tenant, hybrid_search=True)
    await upload(client, auth_headers, bot, "inventory.md", CATALOG)
    r = await search(client, auth_headers, bot, "RAV4 Hybrid XLE Cavalry Blue price")
    top = r["results"][0]
    assert top["keyword_match"] and "RAV4" in top["content"]
    scores = [h["score"] for h in r["results"]]
    assert scores == sorted(scores, reverse=True)


async def test_context_window_includes_neighbours(client, auth_headers, tenant, queue, fake_embeddings):
    bot = await make_bot(
        client, auth_headers, tenant, chunk_size=300, chunk_overlap=0, context_window=1, top_k=1
    )
    await upload(client, auth_headers, bot, "manual.txt", MANUAL)
    r = await search(client, auth_headers, bot, "Step 4 detail")
    [hit] = r["results"]
    assert r["context_window"] == 1
    assert hit["content"] in hit["context"] and len(hit["context"]) > len(hit["content"])

    without = await make_bot(client, auth_headers, tenant, chunk_size=300, chunk_overlap=0, top_k=1)
    await upload(client, auth_headers, without, "manual.txt", MANUAL)
    assert (await search(client, auth_headers, without, "Step 4 detail"))["results"][0]["context"] is None


async def test_search_overrides_try_settings_before_saving(
    client, auth_headers, tenant, queue, fake_embeddings
):
    bot = await make_bot(client, auth_headers, tenant, hybrid_search=False)
    await upload(client, auth_headers, bot, "inventory.md", CATALOG)
    r = await search(
        client, auth_headers, bot, "Is LT2622 available?", min_similarity=0.95, hybrid_search=True
    )
    assert r["hybrid"] is True and [h["exact_match"] for h in r["results"]] == [True]


def test_identifier_query_only_keeps_words_with_digits():
    from app.services.retrieval import identifier_query

    assert identifier_query("Is stock number LT2622 or the RAV4 available in 2027?") == "lt2622 | rav4 | 2027"
    assert identifier_query("Is the Camry in stock?") is None


async def test_common_words_do_not_bypass_threshold(client, auth_headers, tenant, queue, fake_embeddings):
    bot = await make_bot(client, auth_headers, tenant, hybrid_search=True)
    await upload(client, auth_headers, bot, "inventory.md", CATALOG)
    # "stock" and "available" appear in chunks, but plain words only boost ranking.
    r = await search(client, auth_headers, bot, "anything in stock available", min_similarity=0.95)
    assert r["results"] == []
    # Without the strict threshold, plain keyword matches still show up and are flagged.
    r = await search(client, auth_headers, bot, "anything in stock available", min_similarity=0.0)
    assert any(h["keyword_match"] and not h["exact_match"] for h in r["results"])
