import json
import uuid

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Message
from app.services.documents import process_document
from app.services.llm import LLMError

pytestmark = pytest.mark.anyio

V1 = settings.api_v1_prefix
TENANTS = f"{V1}/admin/tenants"
CHAT = f"{V1}/chat"
KB = b"# Warranty\n\n## Hybrid battery\n\nThe hybrid battery warranty is 10 years or 150,000 miles.\n"


@pytest.fixture
async def setup(client, auth_headers, tenant_login):
    tenant = (
        await client.post(TENANTS, json={"name": f"Chat {uuid.uuid4().hex[:6]}"}, headers=auth_headers)
    ).json()
    for provider in ("openai", "google"):
        await client.put(
            f"{TENANTS}/{tenant['id']}/provider-keys/{provider}",
            json={"api_key": f"sk-{provider}-tenant-key"},
            headers=await tenant_login(tenant["id"]),
        )
    bot = (
        await client.post(
            f"{TENANTS}/{tenant['id']}/bots",
            json={
                "name": "Sales",
                "config": {
                    "model": {"provider": "openai", "model": "gpt-6-luna", "system_prompt": "Be helpful."}
                },
            },
            headers=auth_headers,
        )
    ).json()
    created = (
        await client.post(
            f"{TENANTS}/{tenant['id']}/bots/{bot['id']}/api-keys",
            json={"name": "Website"},
            headers=auth_headers,
        )
    ).json()
    return {"tenant": tenant, "bot": bot, "key": created["key"], "key_id": created["id"]}


def bearer(key):
    return {"Authorization": f"Bearer {key}"}


# ---------- API keys ----------


async def test_api_key_lifecycle(client, auth_headers, setup):
    base = f"{TENANTS}/{setup['tenant']['id']}/bots/{setup['bot']['id']}/api-keys"
    assert setup["key"].startswith("sk_") and len(setup["key"]) > 40
    listed = (await client.get(base, headers=auth_headers)).json()
    assert [k["key_prefix"] for k in listed] == [setup["key"][:10]]
    assert "key" not in listed[0] and setup["key"] not in json.dumps(listed)  # never shown again

    assert (await client.delete(f"{base}/{setup['key_id']}", headers=auth_headers)).status_code == 204
    assert (await client.get(base, headers=auth_headers)).json()[0]["revoked_at"] is not None
    r = await client.post(CHAT, json={"message": "hi"}, headers=bearer(setup["key"]))
    assert r.status_code == 401


async def test_key_is_stored_hashed(client, auth_headers, setup):
    from app.models import BotApiKey

    async with SessionLocal() as db:
        row = await db.get(BotApiKey, uuid.UUID(setup["key_id"]))
    assert setup["key"] not in row.key_hash and len(row.key_hash) == 64


# ---------- auth and availability ----------


@pytest.mark.parametrize(
    "header", [{}, {"Authorization": "Bearer sk_not-a-real-key"}, {"Authorization": "Bearer x"}]
)
async def test_chat_requires_valid_key(client, header):
    r = await client.post(CHAT, json={"message": "hi"}, headers=header)
    assert r.status_code == 401


async def test_admin_token_is_not_a_chat_key(client, auth_headers):
    assert (await client.post(CHAT, json={"message": "hi"}, headers=auth_headers)).status_code == 401


async def test_inactive_bot_and_suspended_tenant(client, auth_headers, setup, fake_chat):
    bot_url = f"{TENANTS}/{setup['tenant']['id']}/bots/{setup['bot']['id']}"
    await client.patch(bot_url, json={"status": "inactive"}, headers=auth_headers)
    r = await client.post(CHAT, json={"message": "hi"}, headers=bearer(setup["key"]))
    assert r.status_code == 403 and "not active" in r.json()["detail"]

    await client.patch(bot_url, json={"status": "active"}, headers=auth_headers)
    await client.patch(
        f"{TENANTS}/{setup['tenant']['id']}", json={"status": "suspended"}, headers=auth_headers
    )
    r = await client.post(CHAT, json={"message": "hi"}, headers=bearer(setup["key"]))
    assert r.status_code == 403 and "suspended" in r.json()["detail"]


async def test_deleted_bot_key_stops_working(client, auth_headers, setup, fake_chat):
    await client.delete(f"{TENANTS}/{setup['tenant']['id']}/bots/{setup['bot']['id']}", headers=auth_headers)
    assert (await client.post(CHAT, json={"message": "hi"}, headers=bearer(setup["key"]))).status_code == 401


# ---------- JSON chat ----------


async def test_chat_json_and_follow_up(client, setup, fake_chat):
    r = await client.post(
        CHAT, json={"message": "Hello there", "user_id": "cust-42"}, headers=bearer(setup["key"])
    )
    assert r.status_code == 200
    first = r.json()
    assert first["answer"] == "Echo: Hello there"
    assert first["usage"] == {"input_tokens": 11, "output_tokens": 7} and first["finish_reason"] == "stop"
    call = fake_chat.calls[0]
    assert call["provider"] == "openai" and call["settings"].model == "gpt-6-luna"
    assert call["system"] == "Be helpful."  # knowledge base off: no excerpts

    r = await client.post(
        CHAT,
        json={"message": "And again", "conversation_id": first["conversation_id"], "user_id": "cust-42"},
        headers=bearer(setup["key"]),
    )
    assert r.json()["conversation_id"] == first["conversation_id"]
    turns = [(t.role, t.content) for t in fake_chat.calls[1]["turns"]]
    assert turns == [("user", "Hello there"), ("assistant", "Echo: Hello there"), ("user", "And again")]

    history = (
        await client.get(
            f"{CHAT}/conversations/{first['conversation_id']}/messages", headers=bearer(setup["key"])
        )
    ).json()
    assert [(m["role"], m["content"]) for m in history] == [
        ("user", "Hello there"),
        ("assistant", "Echo: Hello there"),
        ("user", "And again"),
        ("assistant", "Echo: And again"),
    ]


async def test_conversations_are_scoped_to_the_bot(client, auth_headers, setup, fake_chat):
    first = (await client.post(CHAT, json={"message": "Hi"}, headers=bearer(setup["key"]))).json()
    other_bot = (
        await client.post(
            f"{TENANTS}/{setup['tenant']['id']}/bots",
            json={"name": "Other", "config": {"model": {"provider": "openai", "model": "gpt-6-luna"}}},
            headers=auth_headers,
        )
    ).json()
    other_key = (
        await client.post(
            f"{TENANTS}/{setup['tenant']['id']}/bots/{other_bot['id']}/api-keys",
            json={"name": "k"},
            headers=auth_headers,
        )
    ).json()["key"]
    r = await client.post(
        CHAT, json={"message": "x", "conversation_id": first["conversation_id"]}, headers=bearer(other_key)
    )
    assert r.status_code == 404
    r = await client.get(
        f"{CHAT}/conversations/{first['conversation_id']}/messages", headers=bearer(other_key)
    )
    assert r.status_code == 404


@pytest.mark.parametrize("other_user", [{"user_id": "cust-99"}, {}])
async def test_conversation_belongs_to_its_user(client, setup, fake_chat, other_user):
    first = (
        await client.post(CHAT, json={"message": "Hi", "user_id": "cust-42"}, headers=bearer(setup["key"]))
    ).json()
    r = await client.post(
        CHAT,
        json={"message": "What did I ask?", "conversation_id": first["conversation_id"], **other_user},
        headers=bearer(setup["key"]),
    )
    assert r.status_code == 404 and len(fake_chat.calls) == 1


async def test_message_validation(client, setup, fake_chat, monkeypatch):
    assert (await client.post(CHAT, json={"message": "   "}, headers=bearer(setup["key"]))).status_code == 422
    monkeypatch.setattr(settings, "chat_max_message_chars", 10)
    r = await client.post(CHAT, json={"message": "x" * 11}, headers=bearer(setup["key"]))
    assert r.status_code == 422 and "x" * 11 not in r.text  # input never echoed


async def test_provider_error_keeps_user_message(client, setup, fake_chat):
    fake_chat.error = LLMError("OpenAI rejected the bot's API key.")
    r = await client.post(CHAT, json={"message": "Will this fail?"}, headers=bearer(setup["key"]))
    assert r.status_code == 502 and r.json()["detail"] == "OpenAI rejected the bot's API key."
    async with SessionLocal() as db:
        roles = [
            m.role
            for m in await db.scalars(select(Message).where(Message.bot_id == uuid.UUID(setup["bot"]["id"])))
        ]
    assert roles == ["user"]


async def test_refusal_gets_a_polite_reply(client, setup, fake_chat):
    fake_chat.finish_reason = "refusal"
    r = (await client.post(CHAT, json={"message": "something"}, headers=bearer(setup["key"]))).json()
    assert r["finish_reason"] == "refusal" and r["answer"] == "Sorry, I can't help with that request."


async def test_rate_limit(client, setup, fake_chat, monkeypatch):
    monkeypatch.setattr(settings, "chat_rate_limit_per_minute", 2)
    codes = [
        (await client.post(CHAT, json={"message": "hi"}, headers=bearer(setup["key"]))) for _ in range(3)
    ]
    assert [r.status_code for r in codes] == [200, 200, 429]
    assert int(codes[2].headers["retry-after"]) > 0


# ---------- knowledge base ----------


async def test_knowledge_base_feeds_the_prompt(
    client, auth_headers, setup, fake_chat, fake_embeddings, queue
):
    bot_path = f"{TENANTS}/{setup['tenant']['id']}/bots/{setup['bot']['id']}"
    await client.patch(bot_path, json={"config": {"rag": {"enabled": True}}}, headers=auth_headers)
    doc = (
        await client.post(f"{bot_path}/documents", files={"file": ("kb.md", KB)}, headers=auth_headers)
    ).json()
    async with SessionLocal() as db:
        await process_document(db, uuid.UUID(doc["id"]))

    r = (
        await client.post(
            CHAT, json={"message": "How long is the hybrid battery warranty?"}, headers=bearer(setup["key"])
        )
    ).json()
    assert r["sources"] and r["sources"][0]["section"] == "Warranty > Hybrid battery"
    system = fake_chat.calls[0]["system"]
    assert system.startswith("Be helpful.") and "## Knowledge base" in system
    assert "10 years or 150,000 miles" in system and 'source="kb.md > Warranty > Hybrid battery"' in system

    async with SessionLocal() as db:
        reply = await db.get(Message, uuid.UUID(r["message_id"]))
    assert reply.sources == r["sources"] and reply.provider == "openai" and reply.latency_ms is not None


async def test_retrieval_failure_still_answers(client, auth_headers, setup, fake_chat, monkeypatch):
    from app.services import retrieval

    async def broken(*args, **kwargs):
        raise RuntimeError("vector store down")

    monkeypatch.setattr(retrieval, "search_bot", broken)
    bot_path = f"{TENANTS}/{setup['tenant']['id']}/bots/{setup['bot']['id']}"
    await client.patch(bot_path, json={"config": {"rag": {"enabled": True}}}, headers=auth_headers)
    r = await client.post(CHAT, json={"message": "Still there?"}, headers=bearer(setup["key"]))
    assert r.status_code == 200 and r.json()["sources"] == []


# ---------- streaming ----------


def parse_sse(text):
    events = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


async def test_streaming(client, setup, fake_chat):
    r = await client.post(
        CHAT, json={"message": "stream me please", "stream": True}, headers=bearer(setup["key"])
    )
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(r.text)
    names = [name for name, _ in events]
    assert names[0] == "start" and names[1] == "sources" and names[-1] == "done"
    assert "".join(d["text"] for n, d in events if n == "delta").strip() == "Echo: stream me please"
    done = events[-1][1]
    assert done["usage"] == {"input_tokens": 11, "output_tokens": 7}
    async with SessionLocal() as db:
        saved = await db.get(Message, uuid.UUID(done["message_id"]))
    assert saved.content == "Echo: stream me please"


async def test_streaming_error_event(client, setup, fake_chat):
    fake_chat.error = LLMError("Google Gemini rate limit or quota reached. Try again shortly.", status=503)
    r = await client.post(CHAT, json={"message": "hi", "stream": True}, headers=bearer(setup["key"]))
    events = parse_sse(r.text)
    assert events[-1] == ("error", {"error": "Google Gemini rate limit or quota reached. Try again shortly."})


async def test_widget_config_matches_admin_settings(client, auth_headers, setup):
    bot_url = f"{TENANTS}/{setup['tenant']['id']}/bots/{setup['bot']['id']}"
    widget = {
        "display_name": "Ava",
        "welcome_message": "Hello from Ava!",
        "primary_color": "#24c3eb",
        "avatar_url": "https://cdn.example.com/ava.png",
        "position": "bottom-left",
    }
    await client.patch(bot_url, json={"config": {"widget": widget}}, headers=auth_headers)
    r = await client.get(f"{CHAT}/config", headers=bearer(setup["key"]))
    assert r.status_code == 200
    assert r.json() == {**widget, "bot_name": "Sales", "active": True}

    await client.patch(
        bot_url,
        json={"status": "inactive", "config": {"widget": {"display_name": None}}},
        headers=auth_headers,
    )
    r = (await client.get(f"{CHAT}/config", headers=bearer(setup["key"]))).json()
    assert r["display_name"] == "Sales" and r["active"] is False  # falls back to the bot name
    assert (await client.get(f"{CHAT}/config")).status_code == 401
