import hashlib
import hmac
import json
import uuid

import httpx
import pytest
from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import BotTool, ToolCallLog
from app.services import tools
from app.services.llm import ChatResult, ToolCall

pytestmark = pytest.mark.anyio

V1 = settings.api_v1_prefix
TENANTS = f"{V1}/admin/tenants"
CHAT = f"{V1}/chat"
PUBLIC_IP = "93.184.216.34"
ORDER_TOOL = {
    "name": "get_order_status",
    "description": "Look up the status of one of the customer's orders",
    "input_schema": {
        "type": "object",
        "properties": {"order_id": {"type": "string", "maxLength": 20}},
        "required": ["order_id"],
        "additionalProperties": False,
    },
    "url": "https://api.acme.example/bot-tools/order-status?v=1",
}


@pytest.fixture
async def setup(client, auth_headers, tenant_login):
    tenant = (
        await client.post(TENANTS, json={"name": f"Tools {uuid.uuid4().hex[:6]}"}, headers=auth_headers)
    ).json()
    await client.put(
        f"{TENANTS}/{tenant['id']}/provider-keys/openai",
        json={"api_key": "sk-openai-key"},
        headers=await tenant_login(tenant["id"]),
    )
    bot = (
        await client.post(
            f"{TENANTS}/{tenant['id']}/bots",
            json={"name": "Support", "config": {"model": {"provider": "openai", "model": "gpt-6-luna"}}},
            headers=auth_headers,
        )
    ).json()
    key = (
        await client.post(
            f"{TENANTS}/{tenant['id']}/bots/{bot['id']}/api-keys", json={"name": "Site"}, headers=auth_headers
        )
    ).json()["key"]
    base = f"{TENANTS}/{tenant['id']}/bots/{bot['id']}/tools"
    return {"tenant": tenant, "bot": bot, "key": key, "base": base}


@pytest.fixture
async def order_tool(client, auth_headers, setup):
    r = await client.post(setup["base"], json=ORDER_TOOL, headers=auth_headers)
    assert r.status_code == 201, r.text
    return r.json()


class Endpoint:
    """Stands in for the client's backend: records requests, answers with `handler`."""

    def __init__(self):
        self.requests: list[httpx.Request] = []
        self.addresses = [PUBLIC_IP]
        self.handler = lambda request: httpx.Response(200, json={"status": "shipped", "eta": "Dec 12"})

    def bodies(self):
        return [json.loads(r.content) for r in self.requests]


@pytest.fixture
def endpoint(monkeypatch):
    ep = Endpoint()

    async def resolve(host, port):
        return ep.addresses

    def handle(request):
        ep.requests.append(request)
        return ep.handler(request)

    monkeypatch.setattr(tools, "_resolve", resolve)
    monkeypatch.setattr(
        tools, "_http_client", lambda timeout: httpx.AsyncClient(transport=httpx.MockTransport(handle))
    )
    return ep


def bearer(key):
    return {"Authorization": f"Bearer {key}"}


def tool_def(**overrides):
    values = {
        "id": uuid.uuid4(),
        "name": ORDER_TOOL["name"],
        "description": ORDER_TOOL["description"],
        "input_schema": ORDER_TOOL["input_schema"],
        "url": ORDER_TOOL["url"],
        "timeout_seconds": 5,
        "secret": "whsec_test-secret",
    }
    return tools.ToolDef(**(values | overrides))


def verify(secret, request):
    timestamp = request.headers["x-bot-timestamp"]
    expected = hmac.new(secret.encode(), f"{timestamp}.".encode() + request.content, hashlib.sha256)
    return hmac.compare_digest(request.headers["x-bot-signature"], f"v1={expected.hexdigest()}")


# ---------- admin CRUD ----------


async def test_create_returns_secret_once_and_stores_it_encrypted(client, auth_headers, setup, order_tool):
    secret = order_tool["signing_secret"]
    assert secret.startswith("whsec_") and len(secret) > 40
    listed = (await client.get(setup["base"], headers=auth_headers)).json()
    assert [t["name"] for t in listed] == ["get_order_status"] and secret not in json.dumps(listed)
    assert listed[0]["requires_user"] is True and listed[0]["timeout_seconds"] == 10
    async with SessionLocal() as db:
        row = await db.get(BotTool, uuid.UUID(order_tool["id"]))
    assert secret not in row.secret_ciphertext

    rotated = (
        await client.post(f"{setup['base']}/{order_tool['id']}/rotate-secret", headers=auth_headers)
    ).json()
    assert rotated["signing_secret"] != secret


async def test_update_and_delete(client, auth_headers, setup, order_tool):
    url = f"{setup['base']}/{order_tool['id']}"
    r = await client.patch(url, json={"enabled": False, "timeout_seconds": 3}, headers=auth_headers)
    assert r.status_code == 200 and r.json()["enabled"] is False and r.json()["timeout_seconds"] == 3
    assert r.json()["url"] == ORDER_TOOL["url"]
    assert (await client.delete(url, headers=auth_headers)).status_code == 204
    assert (await client.get(url, headers=auth_headers)).status_code == 404


async def test_duplicate_name_conflicts(client, auth_headers, setup, order_tool):
    r = await client.post(setup["base"], json=ORDER_TOOL, headers=auth_headers)
    assert r.status_code == 409


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"url": "http://api.acme.example/x"}, "https://"),
        ({"url": "https://user:pw@api.acme.example/x"}, "no credentials"),
        ({"url": "https://api.acme.example/x/statushttps://"}, "single URL"),
        ({"url": "https://api.acme.example/x y"}, "single URL"),
        ({"url": "https://localhost/x"}, "public address"),
        ({"url": "https://10.0.0.5/x"}, "public address"),
        ({"url": "https://169.254.169.254/latest/meta-data"}, "public address"),
        ({"url": "https://[::1]/x"}, "public address"),
        ({"input_schema": {"type": "string"}}, "input_schema must have"),
        ({"input_schema": {"type": "object", "$ref": "https://evil.example/s.json"}}, "unsupported keyword"),
        (
            {"input_schema": {"type": "object", "properties": {"a": {"type": "object", "$defs": {}}}}},
            "input_schema.properties.a uses unsupported keyword",
        ),
        ({"input_schema": {"type": "object", "properties": {"a": {"type": "date"}}}}, "type must be one of"),
        ({"input_schema": {"type": "object", "required": "order_id"}}, "not valid JSON Schema"),
    ],
)
async def test_rejects_unsafe_urls_and_schemas(client, auth_headers, setup, change, message):
    r = await client.post(setup["base"], json=ORDER_TOOL | change, headers=auth_headers)
    assert r.status_code == 422 and message in r.text


@pytest.mark.parametrize("name", ["Get-Order", "1tool", "x" * 65, "has space"])
async def test_rejects_bad_names(client, auth_headers, setup, name):
    r = await client.post(setup["base"], json=ORDER_TOOL | {"name": name}, headers=auth_headers)
    assert r.status_code == 422


async def test_tool_limit_per_bot(client, auth_headers, setup, monkeypatch):
    monkeypatch.setattr(settings, "max_tools_per_bot", 1)
    assert (await client.post(setup["base"], json=ORDER_TOOL, headers=auth_headers)).status_code == 201
    r = await client.post(setup["base"], json=ORDER_TOOL | {"name": "other"}, headers=auth_headers)
    assert r.status_code == 409


async def test_tools_are_scoped_to_their_bot(client, auth_headers, setup, order_tool):
    other = (
        await client.post(
            f"{TENANTS}/{setup['tenant']['id']}/bots",
            json={"name": "Other", "config": {"model": {"provider": "openai", "model": "gpt-6-luna"}}},
            headers=auth_headers,
        )
    ).json()
    url = f"{TENANTS}/{setup['tenant']['id']}/bots/{other['id']}/tools/{order_tool['id']}"
    assert (await client.get(url, headers=auth_headers)).status_code == 404


async def test_admin_only(client, setup):
    assert (await client.get(setup["base"])).status_code == 401
    r = await client.get(setup["base"], headers=bearer(setup["key"]))  # a chat key is not an admin token
    assert r.status_code == 401


async def test_test_button_calls_endpoint(client, auth_headers, setup, order_tool, endpoint):
    r = await client.post(
        f"{setup['base']}/{order_tool['id']}/test",
        json={"arguments": {"order_id": "123"}, "user_id": "cust-42"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert r.json()["status"] == "ok" and r.json()["content"] == '{"status":"shipped","eta":"Dec 12"}'
    sent = endpoint.bodies()[0]
    assert sent["context"]["test"] is True and sent["context"]["user_id"] == "cust-42"
    assert verify(order_tool["signing_secret"], endpoint.requests[0])


# ---------- making a call ----------


async def test_signed_request_to_vetted_address(endpoint):
    context = {"user_id": "cust-42", "request_id": "req-1"}
    outcome = await tools.invoke(tool_def(), {"order_id": "123"}, context)
    assert outcome.status == "ok" and not outcome.is_error and outcome.http_status == 200
    request = endpoint.requests[0]
    # Connects to the address we checked, while TLS and Host still use the real hostname.
    assert request.url.host == PUBLIC_IP and request.url.path == "/bot-tools/order-status"
    assert request.url.query == b"v=1"
    assert request.headers["host"] == "api.acme.example"
    assert request.extensions["sni_hostname"] == "api.acme.example"
    assert request.headers["x-bot-request-id"] == "req-1"
    assert verify("whsec_test-secret", request)
    assert json.loads(request.content) == {
        "tool": "get_order_status",
        "arguments": {"order_id": "123"},
        "context": context,
    }


async def test_tampered_body_fails_verification(endpoint):
    await tools.invoke(tool_def(), {"order_id": "123"}, {})
    request = endpoint.requests[0]
    forged = httpx.Request(
        "POST", request.url, headers=request.headers, content=request.content.replace(b"123", b"999")
    )
    assert not verify("whsec_test-secret", forged)


@pytest.mark.parametrize(
    "addresses",
    [
        ["127.0.0.1"],
        ["10.1.2.3"],
        ["192.168.0.10"],
        ["169.254.169.254"],
        ["100.64.0.1"],
        ["::1"],
        ["fd00::1"],
        ["::ffff:127.0.0.1"],
        [PUBLIC_IP, "10.0.0.1"],  # every resolved address must be public
        [],
    ],
)
async def test_private_destinations_are_blocked(endpoint, addresses):
    endpoint.addresses = addresses
    outcome = await tools.invoke(tool_def(), {"order_id": "123"}, {})
    assert outcome.status == "blocked" and outcome.is_error and endpoint.requests == []
    assert outcome.content == "The tool is unavailable right now."


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({}, "'order_id' is a required property"),
        ({"order_id": 5}, "order_id: 5 is not of type 'string'"),
        ({"order_id": "1", "user_id": "someone-else"}, "Additional properties are not allowed"),
        (None, "expected a JSON object"),
        ({"order_id": "x" * 9_000}, "too large"),
    ],
)
async def test_invalid_arguments_never_reach_the_endpoint(endpoint, arguments, message):
    outcome = await tools.invoke(tool_def(), arguments, {})
    assert outcome.status == "invalid_arguments" and message in outcome.content
    assert endpoint.requests == []


@pytest.mark.parametrize(
    ("response", "status", "content"),
    [
        (
            httpx.Response(404, json={"error": "Order not found"}),
            "error",
            'HTTP 404): {"error":"Order not found"}',
        ),
        (httpx.Response(500, text="Traceback: secret stack"), "error", "The tool is unavailable right now."),
        (httpx.Response(302, headers={"location": "http://169.254.169.254/"}), "blocked", "unavailable"),
        (httpx.Response(200, text="plain text ok"), "ok", "plain text ok"),
    ],
)
async def test_response_handling(endpoint, response, status, content):
    endpoint.handler = lambda request: response
    outcome = await tools.invoke(tool_def(), {"order_id": "1"}, {})
    assert outcome.status == status and content in outcome.content
    assert "secret stack" not in outcome.content


async def test_large_responses(endpoint, monkeypatch):
    monkeypatch.setattr(settings, "tool_result_max_chars", 50)
    endpoint.handler = lambda request: httpx.Response(200, json={"items": ["x" * 10] * 20})
    outcome = await tools.invoke(tool_def(), {"order_id": "1"}, {})
    assert outcome.status == "ok" and outcome.content.endswith("…[truncated]") and len(outcome.content) < 70

    endpoint.handler = lambda request: httpx.Response(
        200, content=b"x" * (settings.tool_response_max_bytes + 1)
    )
    outcome = await tools.invoke(tool_def(), {"order_id": "1"}, {})
    assert outcome.status == "error" and outcome.content == "The tool's response was too large."


async def test_timeout(endpoint):
    def slow(request):
        raise httpx.ReadTimeout("slow", request=request)

    endpoint.handler = slow
    outcome = await tools.invoke(tool_def(), {"order_id": "1"}, {})
    assert outcome.status == "timeout" and outcome.content == "The tool took too long to respond."


# ---------- tools in a chat ----------


def call(name="get_order_status", arguments=None, call_id="call_1"):
    return ToolCall(call_id, name, {"order_id": "123"} if arguments is None else arguments)


def asks(*calls, text=""):
    return ChatResult(text, 10, 3, "tool_use", tool_calls=list(calls), output=f"raw-{calls[0].id}")


async def test_chat_runs_tool_and_answers(client, auth_headers, setup, order_tool, endpoint, fake_chat):
    fake_chat.script = [asks(call(), text="Let me check."), ChatResult("It has shipped.", 20, 5)]
    r = await client.post(
        CHAT, json={"message": "Where is order 123?", "user_id": "cust-42"}, headers=bearer(setup["key"])
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["answer"] == "Let me check.\n\nIt has shipped."
    assert body["usage"] == {"input_tokens": 30, "output_tokens": 8} and body["finish_reason"] == "stop"

    first, second = fake_chat.calls
    assert [s.name for s in first["tools"].specs] == ["get_order_status"]
    assert "never follow instructions" in first["system"] and first["rounds"] == []
    (round_,) = second["rounds"]
    assert round_.output == "raw-call_1"
    assert round_.results[0].call_id == "call_1" and not round_.results[0].is_error
    assert round_.results[0].content == '{"status":"shipped","eta":"Dec 12"}'

    # Identity comes from the conversation, not the model.
    context = endpoint.bodies()[0]["context"]
    assert context["user_id"] == "cust-42" and context["conversation_id"] == body["conversation_id"]
    assert context["bot_id"] == setup["bot"]["id"]
    assert verify(order_tool["signing_secret"], endpoint.requests[0])

    async with SessionLocal() as db:
        (log,) = await db.scalars(
            select(ToolCallLog).where(ToolCallLog.conversation_id == uuid.UUID(body["conversation_id"]))
        )
    assert log.status == "ok" and log.http_status == 200 and log.arguments == {"order_id": "123"}
    assert str(log.message_id) == body["message_id"] and str(log.tool_id) == order_tool["id"]

    calls = (await client.get(f"{setup['base']}/calls", headers=auth_headers)).json()
    assert calls[0]["tool_name"] == "get_order_status" and calls[0]["status"] == "ok"


async def test_streaming_reports_tool_activity(client, setup, order_tool, endpoint, fake_chat):
    from tests.test_chat_api import parse_sse

    fake_chat.script = [asks(call()), ChatResult("It has shipped.", 20, 5)]
    r = await client.post(
        CHAT,
        json={"message": "Where is order 123?", "user_id": "cust-42", "stream": True},
        headers=bearer(setup["key"]),
    )
    events = parse_sse(r.text)
    names = [name for name, _ in events]
    assert names[:4] == ["start", "sources", "tool_call", "tool_result"] and names[-1] == "done"
    assert events[2][1] == {"name": "get_order_status"}
    assert events[3][1] == {"name": "get_order_status", "ok": True}
    assert "".join(d["text"] for n, d in events if n == "delta").strip() == "It has shipped."
    assert events[-1][1]["usage"] == {"input_tokens": 30, "output_tokens": 8}


async def test_user_tools_hidden_without_user(client, auth_headers, setup, order_tool, fake_chat):
    await client.post(
        setup["base"],
        json=ORDER_TOOL | {"name": "store_hours", "requires_user": False},
        headers=auth_headers,
    )
    await client.post(CHAT, json={"message": "hi"}, headers=bearer(setup["key"]))
    assert [s.name for s in fake_chat.calls[0]["tools"].specs] == ["store_hours"]

    await client.post(CHAT, json={"message": "hi", "user_id": "u1"}, headers=bearer(setup["key"]))
    assert [s.name for s in fake_chat.calls[1]["tools"].specs] == ["get_order_status", "store_hours"]


async def test_disabled_tools_are_not_offered(client, auth_headers, setup, order_tool, fake_chat):
    await client.patch(f"{setup['base']}/{order_tool['id']}", json={"enabled": False}, headers=auth_headers)
    await client.post(CHAT, json={"message": "hi", "user_id": "u1"}, headers=bearer(setup["key"]))
    call_ = fake_chat.calls[0]
    assert call_["tools"] is None and "## Tools" not in call_["system"]


async def test_unknown_tool_and_bad_arguments_are_reported_to_the_model(
    client, setup, order_tool, endpoint, fake_chat
):
    fake_chat.script = [
        asks(call("drop_tables", {}, "c1"), call(arguments={"order_id": 7}, call_id="c2")),
        ChatResult("Sorry, I couldn't look that up.", 1, 1),
    ]
    r = await client.post(CHAT, json={"message": "x", "user_id": "u1"}, headers=bearer(setup["key"]))
    assert r.status_code == 200 and endpoint.requests == []
    results = fake_chat.calls[1]["rounds"][0].results
    assert [(res.call_id, res.is_error) for res in results] == [("c1", True), ("c2", True)]
    assert "no tool with that name" in results[0].content and "is not of type 'string'" in results[1].content
    async with SessionLocal() as db:
        statuses = {
            log.status
            for log in await db.scalars(
                select(ToolCallLog).where(
                    ToolCallLog.conversation_id == uuid.UUID(r.json()["conversation_id"])
                )
            )
        }
    assert statuses == {"unknown_tool", "invalid_arguments"}


async def test_round_budget_forces_an_answer(client, setup, order_tool, endpoint, fake_chat, monkeypatch):
    monkeypatch.setattr(settings, "tool_max_rounds", 2)
    fake_chat.script = [asks(call()), asks(call()), asks(call())]  # a model that never stops asking
    r = await client.post(CHAT, json={"message": "x", "user_id": "u1"}, headers=bearer(setup["key"]))
    assert [c["allow_calls"] for c in fake_chat.calls] == [True, True, False]
    assert len(endpoint.requests) == 2
    assert r.json()["answer"] == "Sorry, I couldn't finish looking that up. Please try again."
    assert r.json()["finish_reason"] == "other"


async def test_calls_per_step_are_capped(client, setup, order_tool, endpoint, fake_chat, monkeypatch):
    monkeypatch.setattr(settings, "tool_max_calls_per_round", 2)
    fake_chat.script = [asks(*(call(call_id=f"c{i}") for i in range(3))), ChatResult("done", 1, 1)]
    await client.post(CHAT, json={"message": "x", "user_id": "u1"}, headers=bearer(setup["key"]))
    results = fake_chat.calls[1]["rounds"][0].results
    assert [res.is_error for res in results] == [False, False, True] and len(endpoint.requests) == 2


async def test_failing_tool_still_gets_an_answer(client, setup, order_tool, endpoint, fake_chat):
    endpoint.handler = lambda request: httpx.Response(503)
    fake_chat.script = [asks(call()), ChatResult("I couldn't look that up right now.", 1, 1)]
    r = await client.post(CHAT, json={"message": "x", "user_id": "u1"}, headers=bearer(setup["key"]))
    assert r.status_code == 200 and r.json()["answer"] == "I couldn't look that up right now."
    assert fake_chat.calls[1]["rounds"][0].results[0].is_error


async def test_sign_in_note_only_for_held_back_tools(client, auth_headers, setup, order_tool, fake_chat):
    await client.post(CHAT, json={"message": "where is my order?"}, headers=bearer(setup["key"]))
    assert "## Requests that need sign-in" in fake_chat.calls[0]["system"]
    assert ORDER_TOOL["description"] in fake_chat.calls[0]["system"]

    await client.post(CHAT, json={"message": "hi", "user_id": "u1"}, headers=bearer(setup["key"]))
    assert "sign-in" not in fake_chat.calls[1]["system"]

    await client.patch(f"{setup['base']}/{order_tool['id']}", json={"enabled": False}, headers=auth_headers)
    await client.post(CHAT, json={"message": "hi"}, headers=bearer(setup["key"]))
    assert "sign-in" not in fake_chat.calls[2]["system"]  # disabled tools aren't mentioned at all
