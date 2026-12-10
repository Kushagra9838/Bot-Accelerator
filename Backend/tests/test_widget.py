import json
import uuid

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Conversation
from app.services.widget import origin_allowed

pytestmark = pytest.mark.anyio

V1 = settings.api_v1_prefix
TENANTS = f"{V1}/admin/tenants"
SITE = "https://shop.acme.example"
VISITOR = "visitor-" + uuid.uuid4().hex
TOOL = {
    "name": "get_order_status",
    "description": "Look up one of the signed-in customer's orders",
    "input_schema": {"type": "object", "properties": {}},
    "url": "https://api.acme.example/bot-tools/orders",
}


@pytest.fixture
async def setup(client, auth_headers, tenant_login):
    tenant = (
        await client.post(TENANTS, json={"name": f"Widget {uuid.uuid4().hex[:6]}"}, headers=auth_headers)
    ).json()
    await client.put(
        f"{TENANTS}/{tenant['id']}/provider-keys/openai",
        json={"api_key": "sk-openai-key"},
        headers=await tenant_login(tenant["id"]),
    )
    bot = (
        await client.post(
            f"{TENANTS}/{tenant['id']}/bots",
            json={
                "name": "Concierge",
                "config": {
                    "model": {"provider": "openai", "model": "gpt-6-luna"},
                    "widget": {"display_name": "Acme help", "primary_color": "#111111"},
                    "embed": {"allowed_domains": ["shop.acme.example", "*.preview.acme.example"]},
                },
            },
            headers=auth_headers,
        )
    ).json()
    bot_url = f"{TENANTS}/{tenant['id']}/bots/{bot['id']}"
    return {"tenant": tenant, "bot": bot, "bot_url": bot_url, "widget": f"{V1}/widget/{bot['public_key']}"}


def parse_sse(text):
    events = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.split("\n"))
        events.append((lines["event"], json.loads(lines["data"])))
    return events


async def chat(client, setup, message="hi", visitor=VISITOR, conversation_id=None, origin=SITE):
    body = {"message": message, "visitor_id": visitor, "conversation_id": conversation_id}
    return await client.post(f"{setup['widget']}/chat", json=body, headers={"Origin": origin})


# ---------- origin matching ----------


@pytest.mark.parametrize(
    ("origin", "allowed"),
    [
        ("https://shop.acme.example", True),
        ("http://shop.acme.example", True),
        ("https://SHOP.acme.example", True),
        ("https://evil.example", False),
        ("https://shop.acme.example.evil.example", False),
        ("https://xshop.acme.example", False),
        ("https://shop.acme.example:8443", False),  # entry without a port = default port only
        ("https://a.preview.acme.example", True),
        ("https://a.b.preview.acme.example", True),
        ("https://preview.acme.example", False),  # wildcard doesn't include the apex
        ("http://localhost:3000", True),
        ("http://localhost:3001", False),
        ("http://localhost", False),
        ("null", False),
        ("", False),
        (None, False),
        ("file://shop.acme.example", False),
        ("https://shop.acme.example/path", False),
    ],
)
async def test_origin_allowed(origin, allowed):
    domains = ["shop.acme.example", "*.preview.acme.example", "localhost:3000"]
    assert origin_allowed(origin, domains) is allowed


async def test_no_domains_allows_nothing():
    assert origin_allowed(SITE, []) is False


# ---------- config & CORS ----------


async def test_config_for_allowed_site(client, setup):
    r = await client.get(f"{setup['widget']}/config", headers={"Origin": SITE})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == SITE
    assert "access-control-allow-credentials" not in r.headers
    body = r.json()
    assert body["display_name"] == "Acme help" and body["active"] is True


@pytest.mark.parametrize("headers", [{"Origin": "https://evil.example"}, {}])
async def test_other_sites_are_refused(client, setup, headers):
    assert (await client.get(f"{setup['widget']}/config", headers=headers)).status_code == 403
    r = await client.post(
        f"{setup['widget']}/chat", json={"message": "hi", "visitor_id": VISITOR}, headers=headers
    )
    assert r.status_code == 403


async def test_empty_allow_list_blocks_the_widget(client, auth_headers, setup):
    await client.patch(
        setup["bot_url"], json={"config": {"embed": {"allowed_domains": []}}}, headers=auth_headers
    )
    assert (await client.get(f"{setup['widget']}/config", headers={"Origin": SITE})).status_code == 403


async def test_unknown_or_rotated_key(client, auth_headers, setup):
    assert (await client.get(f"{V1}/widget/pk_nope/config", headers={"Origin": SITE})).status_code == 404
    await client.post(f"{setup['bot_url']}/rotate-key", headers=auth_headers)
    assert (await client.get(f"{setup['widget']}/config", headers={"Origin": SITE})).status_code == 404


async def test_inactive_bot_hides_widget_and_refuses_chat(client, auth_headers, setup, fake_chat):
    await client.patch(setup["bot_url"], json={"status": "inactive"}, headers=auth_headers)
    r = await client.get(f"{setup['widget']}/config", headers={"Origin": SITE})
    assert r.json()["active"] is False
    r = await chat(client, setup)
    assert r.status_code == 503 and r.json()["detail"] == "Chat is unavailable right now."


async def test_preflight(client, setup):
    r = await client.options(
        f"{setup['widget']}/chat",
        headers={
            "Origin": SITE,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert r.status_code == 204
    assert r.headers["access-control-allow-origin"] == SITE
    assert "POST" in r.headers["access-control-allow-methods"]


async def test_admin_api_keeps_its_cors_policy(client):
    r = await client.options(
        f"{TENANTS}", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"}
    )
    assert r.headers.get("access-control-allow-origin") != "https://evil.example"


async def test_script_is_served(client):
    r = await client.get("/widget.js")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/javascript")
    assert "data-bot" in r.text


# ---------- chat ----------


async def test_chat_streams_and_continues_for_same_visitor(client, setup, fake_chat):
    r = await chat(client, setup, "hello")
    assert r.status_code == 200 and r.headers["access-control-allow-origin"] == SITE
    events = parse_sse(r.text)
    assert events[0][0] == "start" and events[-1][0] == "done"
    conversation_id = events[0][1]["conversation_id"]

    async with SessionLocal() as db:
        conv = await db.get(Conversation, uuid.UUID(conversation_id))
    assert (conv.channel, conv.visitor_id, conv.external_user_id, conv.api_key_id) == (
        "widget",
        VISITOR,
        None,
        None,
    )

    r = await chat(client, setup, "again", conversation_id=conversation_id)
    assert parse_sse(r.text)[0][1]["conversation_id"] == conversation_id
    assert [t.content for t in fake_chat.calls[-1]["turns"]][-3:] == ["hello", "Echo: hello", "again"]


async def test_other_visitors_cannot_continue_or_read(client, setup, fake_chat):
    conversation_id = parse_sse((await chat(client, setup)).text)[0][1]["conversation_id"]
    stranger = "visitor-" + uuid.uuid4().hex
    assert (await chat(client, setup, visitor=stranger, conversation_id=conversation_id)).status_code == 404

    history = f"{setup['widget']}/conversations/{conversation_id}/messages"
    r = await client.get(history, headers={"Origin": SITE, "X-Visitor-Id": VISITOR})
    assert [m["role"] for m in r.json()] == ["user", "assistant"]
    r = await client.get(history, headers={"Origin": SITE, "X-Visitor-Id": stranger})
    assert r.status_code == 404


async def test_widget_cannot_continue_api_conversations(client, auth_headers, setup, fake_chat):
    key = (
        await client.post(f"{setup['bot_url']}/api-keys", json={"name": "Site"}, headers=auth_headers)
    ).json()["key"]
    r = await client.post(
        f"{V1}/chat", json={"message": "hi", "user_id": "cust-1"}, headers={"Authorization": f"Bearer {key}"}
    )
    conversation_id = r.json()["conversation_id"]
    assert (await chat(client, setup, conversation_id=conversation_id)).status_code == 404


async def test_widget_never_gets_user_tools(client, auth_headers, setup, fake_chat):
    tools_url = f"{setup['bot_url']}/tools"
    await client.post(tools_url, json=TOOL, headers=auth_headers)
    await client.post(
        tools_url, json=TOOL | {"name": "store_hours", "requires_user": False}, headers=auth_headers
    )

    await chat(client, setup)
    offered = fake_chat.calls[0]["tools"]
    assert [s.name for s in offered.specs] == ["store_hours"]

    async with SessionLocal() as db:
        conv = await db.scalar(
            select(Conversation).where(Conversation.bot_id == uuid.UUID(setup["bot"]["id"]))
        )
    assert conv.external_user_id is None


@pytest.mark.parametrize("visitor", ["short", "has spaces in it!!", "x" * 65])
async def test_visitor_id_is_validated(client, setup, visitor):
    assert (await chat(client, setup, visitor=visitor)).status_code == 422


async def test_daily_limit(client, auth_headers, setup, fake_chat):
    await client.patch(
        setup["bot_url"], json={"config": {"embed": {"daily_message_limit": 2}}}, headers=auth_headers
    )
    assert (await chat(client, setup, visitor="visitor-" + uuid.uuid4().hex)).status_code == 200
    assert (await chat(client, setup, visitor="visitor-" + uuid.uuid4().hex)).status_code == 200
    r = await chat(client, setup, visitor="visitor-" + uuid.uuid4().hex)
    assert r.status_code == 429 and "limit for today" in r.json()["detail"]
    assert r.headers["access-control-allow-origin"] == SITE  # so the widget can show the message


async def test_per_visitor_rate_limit(client, setup, fake_chat, monkeypatch):
    monkeypatch.setattr(settings, "widget_rate_limit_per_minute_per_visitor", 1)
    assert (await chat(client, setup)).status_code == 200
    r = await chat(client, setup)
    assert r.status_code == 429 and "Retry-After" in r.headers


async def test_provider_errors_are_hidden_from_visitors(client, setup, fake_chat):
    from app.services.llm import LLMError

    fake_chat.error = LLMError("OpenAI rejected the bot's API key.", status=502)
    events = parse_sse((await chat(client, setup)).text)
    assert events[-1] == ("error", {"error": "Sorry, I can't reply right now. Please try again in a moment."})


async def test_missing_provider_key_is_hidden_from_visitors(
    client, auth_headers, tenant_login, setup, fake_chat
):
    owner = await tenant_login(setup["tenant"]["id"])
    await client.delete(f"{TENANTS}/{setup['tenant']['id']}/provider-keys/openai", headers=owner)
    await client.patch(setup["bot_url"], json={"status": "active"}, headers=auth_headers)
    r = await chat(client, setup)
    assert r.status_code == 503 and "OpenAI" not in r.text


async def test_anonymous_visitors_are_told_to_sign_in(client, auth_headers, setup, fake_chat):
    await client.post(f"{setup['bot_url']}/tools", json=TOOL, headers=auth_headers)
    await chat(client, setup, "where is my order?")
    call = fake_chat.calls[0]
    assert call["tools"] is None  # nothing callable...
    assert "## Requests that need sign-in" in call["system"]  # ...but the model knows why
    assert f"- {TOOL['description']}" in call["system"]
    assert "Never guess" in call["system"]
