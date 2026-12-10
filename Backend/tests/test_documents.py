import uuid

import pytest

from app.core.config import settings
from app.core.storage import get_storage
from app.db.session import SessionLocal
from app.models import Document
from app.services.documents import process_document
from tests.files import make_pdf

pytestmark = pytest.mark.anyio

TENANTS = f"{settings.api_v1_prefix}/admin/tenants"


@pytest.fixture(autouse=True)
def _embeddings(fake_embeddings):
    return fake_embeddings


@pytest.fixture
async def bot(client, auth_headers, tenant_login):
    tenant = (
        await client.post(TENANTS, json={"name": f"Docs {uuid.uuid4().hex[:6]}"}, headers=auth_headers)
    ).json()
    await client.put(
        f"{TENANTS}/{tenant['id']}/provider-keys/openai",
        json={"api_key": "sk-test-openai-0000"},
        headers=await tenant_login(tenant["id"]),
    )
    bot = (
        await client.post(
            f"{TENANTS}/{tenant['id']}/bots",
            json={"name": "Docs bot", "status": "inactive"},
            headers=auth_headers,
        )
    ).json()
    return bot


def docs_url(bot, suffix=""):
    return f"{TENANTS}/{bot['tenant_id']}/bots/{bot['id']}/documents{suffix}"


async def upload(client, auth_headers, bot, name, data, content_type="application/octet-stream"):
    return await client.post(docs_url(bot), files={"file": (name, data, content_type)}, headers=auth_headers)


async def run_job(document_id):
    async with SessionLocal() as db:
        await process_document(db, uuid.UUID(document_id))


async def test_upload_process_and_read_chunks(client, auth_headers, bot, queue):
    text = "\n\n".join(f"Section {i}: " + "Toyota hybrid details. " * 40 for i in range(5))
    r = await upload(client, auth_headers, bot, "faq.md", text.encode())
    assert r.status_code == 201
    doc = r.json()
    assert (doc["status"], doc["file_type"], doc["filename"]) == ("uploaded", "md", "faq.md")
    assert queue.jobs == [("process_document", (doc["id"],))]

    # Stored privately under a server-generated key.
    async with SessionLocal() as db:
        row = await db.get(Document, uuid.UUID(doc["id"]))
    assert row.storage_key == f"tenants/{bot['tenant_id']}/bots/{bot['id']}/documents/{doc['id']}/original.md"
    assert await get_storage().get(row.storage_key) == text.encode()

    await run_job(doc["id"])
    r = await client.get(docs_url(bot, f"/{doc['id']}"), headers=auth_headers)
    ready = r.json()
    assert ready["status"] == "ready" and ready["chunk_count"] > 1 and ready["error"] is None

    r = await client.get(docs_url(bot, f"/{doc['id']}/chunks"), params={"limit": 2}, headers=auth_headers)
    page = r.json()
    assert page["total"] == ready["chunk_count"] and len(page["items"]) == 2
    assert page["items"][0]["chunk_index"] == 0 and "Section 0" in page["items"][0]["content"]


async def test_markdown_chunks_have_sections(client, auth_headers, bot, queue):
    md = b"# Toyota Lineup\n\n## SUVs\n\nRAV4 | Compact SUV\n\n## Trucks\n\nTundra | Full-size pickup\n"
    doc = (await upload(client, auth_headers, bot, "lineup.md", md)).json()
    await run_job(doc["id"])
    chunks = (await client.get(docs_url(bot, f"/{doc['id']}/chunks"), headers=auth_headers)).json()["items"]
    assert [(c["section"], c["content"]) for c in chunks] == [
        ("Toyota Lineup > SUVs", "RAV4 | Compact SUV"),
        ("Toyota Lineup > Trucks", "Tundra | Full-size pickup"),
    ]


async def test_pdf_chunks_have_page_numbers(client, auth_headers, bot, queue):
    r = await upload(client, auth_headers, bot, "brochure.pdf", make_pdf(["Corolla page", "Camry page"]))
    doc = r.json()
    await run_job(doc["id"])
    chunks = (await client.get(docs_url(bot, f"/{doc['id']}/chunks"), headers=auth_headers)).json()["items"]
    assert [(c["page"], c["section"], c["content"]) for c in chunks] == [
        (1, None, "Corolla page"),
        (2, None, "Camry page"),
    ]
    got = (await client.get(docs_url(bot, f"/{doc['id']}"), headers=auth_headers)).json()
    assert got["page_count"] == 2


async def test_pdf_without_text_fails_with_message(client, auth_headers, bot, queue):
    doc = (await upload(client, auth_headers, bot, "scan.pdf", make_pdf([""]))).json()
    await run_job(doc["id"])
    got = (await client.get(docs_url(bot, f"/{doc['id']}"), headers=auth_headers)).json()
    assert got["status"] == "failed" and "No text could be extracted" in got["error"]


async def test_duplicate_upload_conflicts(client, auth_headers, bot, queue):
    assert (await upload(client, auth_headers, bot, "a.txt", b"same content")).status_code == 201
    r = await upload(client, auth_headers, bot, "b.txt", b"same content")
    assert r.status_code == 409 and "a.txt" in r.json()["detail"]


@pytest.mark.parametrize(("name", "data"), [("x.exe", b"MZ"), ("x.pdf", b"not pdf"), ("x.txt", b"a\x00b")])
async def test_rejects_unsupported(client, auth_headers, bot, queue, name, data):
    r = await upload(client, auth_headers, bot, name, data)
    assert r.status_code == 422
    assert queue.jobs == []


async def test_rejects_too_large(client, auth_headers, bot, queue, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    r = await upload(client, auth_headers, bot, "big.txt", b"a" * (1024 * 1024 + 1))
    assert r.status_code == 413


async def test_reprocess_and_delete(client, auth_headers, bot, queue):
    doc = (await upload(client, auth_headers, bot, "n.txt", b"Some notes about service hours.")).json()
    await run_job(doc["id"])

    r = await client.post(docs_url(bot, f"/{doc['id']}/reprocess"), headers=auth_headers)
    assert r.status_code == 202 and r.json()["status"] == "uploaded"
    assert queue.jobs[-1] == ("process_document", (doc["id"],))
    await run_job(doc["id"])

    async with SessionLocal() as db:
        key = (await db.get(Document, uuid.UUID(doc["id"]))).storage_key
    assert (await client.delete(docs_url(bot, f"/{doc['id']}"), headers=auth_headers)).status_code == 204
    assert (await client.get(docs_url(bot, f"/{doc['id']}"), headers=auth_headers)).status_code == 404
    assert not await get_storage().exists(key)


async def test_documents_scoped_to_bot(client, auth_headers, bot, queue):
    doc = (await upload(client, auth_headers, bot, "n.txt", b"scoped")).json()
    other = (
        await client.post(
            f"{TENANTS}/{bot['tenant_id']}/bots",
            json={"name": "Other", "status": "inactive"},
            headers=auth_headers,
        )
    ).json()
    assert (await client.get(docs_url(other, f"/{doc['id']}"), headers=auth_headers)).status_code == 404
    assert (await client.get(docs_url(other), headers=auth_headers)).json() == []


async def test_requires_admin(client, bot):
    assert (await client.get(docs_url(bot))).status_code == 401
    assert (await client.post(docs_url(bot), files={"file": ("a.txt", b"x")})).status_code == 401
