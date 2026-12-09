import json

import httpx
import pytest

from app.services.llm import ChatSettings, ChatTurn, LLMError, TextDelta, http_base, merge_turns
from app.services.llm.anthropic_client import AnthropicChatClient
from app.services.llm.gemini_client import GeminiChatClient
from app.services.llm.openai_client import OpenAIChatClient, XAIChatClient

pytestmark = pytest.mark.anyio
KEY = "secret-provider-key"
CFG = ChatSettings(model="m-1", temperature=0.3, max_tokens=256)
TURNS = [ChatTurn("user", "Hi"), ChatTurn("assistant", "Hello!"), ChatTurn("user", "Hours?")]


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    async def instant(_):
        return None

    monkeypatch.setattr(http_base.asyncio, "sleep", instant)


def sse(*payloads):
    body = "".join(f"data: {json.dumps(p) if not isinstance(p, str) else p}\n\n" for p in payloads)
    return httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})


async def collect(stream):
    return [event async for event in stream]


def test_merge_turns_alternates_and_starts_with_user():
    turns = [
        ChatTurn("assistant", "orphan"),
        ChatTurn("user", "a"),
        ChatTurn("user", "b"),
        ChatTurn("assistant", "c"),
    ]
    assert [(t.role, t.content) for t in merge_turns(turns)] == [("user", "a\n\nb"), ("assistant", "c")]


# ---------- OpenAI Responses API ----------


async def test_openai_request_and_parse():
    seen = []

    def handle(request):
        seen.append((request, json.loads(request.content)))
        return httpx.Response(
            200,
            json={
                "output": [
                    {"type": "reasoning", "summary": []},
                    {"type": "message", "content": [{"type": "output_text", "text": "Open 9-6."}]},
                ],
                "usage": {"input_tokens": 20, "output_tokens": 5},
            },
        )

    result = await OpenAIChatClient(KEY, httpx.MockTransport(handle)).complete("Be brief.", TURNS, CFG)
    request, body = seen[0]
    assert str(request.url) == "https://api.openai.com/v1/responses"
    assert request.headers["authorization"] == f"Bearer {KEY}"
    assert body["instructions"] == "Be brief." and body["max_output_tokens"] == 256
    assert [m["role"] for m in body["input"]] == ["user", "assistant", "user"] and body["store"] is False
    assert (result.text, result.input_tokens, result.output_tokens, result.finish_reason) == (
        "Open 9-6.",
        20,
        5,
        "stop",
    )


async def test_openai_drops_unsupported_temperature():
    bodies = []

    def handle(request):
        body = json.loads(request.content)
        bodies.append(body)
        if "temperature" in body:
            return httpx.Response(400, json={"error": {"message": "Unsupported parameter: 'temperature'"}})
        return httpx.Response(200, json={"output": [], "usage": {}})

    await OpenAIChatClient(KEY, httpx.MockTransport(handle)).complete("s", TURNS, CFG)
    assert "temperature" in bodies[0] and "temperature" not in bodies[1] and len(bodies) == 2


async def test_openai_stream():
    client = OpenAIChatClient(
        KEY,
        httpx.MockTransport(
            lambda r: sse(
                {"type": "response.output_text.delta", "delta": "Open "},
                {"type": "response.output_text.delta", "delta": "9-6."},
                {
                    "type": "response.completed",
                    "response": {
                        "output": [
                            {"type": "message", "content": [{"type": "output_text", "text": "Open 9-6."}]}
                        ],
                        "usage": {"input_tokens": 3, "output_tokens": 4},
                    },
                },
            )
        ),
    )
    events = await collect(client.stream("s", TURNS, CFG))
    assert [e.text for e in events if isinstance(e, TextDelta)] == ["Open ", "9-6."]
    assert events[-1].text == "Open 9-6." and events[-1].output_tokens == 4


async def test_rejected_key_message_never_contains_key():
    client = OpenAIChatClient(
        KEY, httpx.MockTransport(lambda r: httpx.Response(401, json={"error": {"message": KEY}}))
    )
    with pytest.raises(LLMError) as exc:
        await client.complete("s", TURNS, CFG)
    assert exc.value.message == "OpenAI rejected the bot's API key." and KEY not in exc.value.message


async def test_rate_limit_retries_then_reports_503():
    calls = []

    def handle(request):
        calls.append(1)
        return httpx.Response(429)

    with pytest.raises(LLMError) as exc:
        await OpenAIChatClient(KEY, httpx.MockTransport(handle)).complete("s", TURNS, CFG)
    assert exc.value.status == 503 and len(calls) == 3


# ---------- Gemini ----------


async def test_gemini_request_and_parse():
    seen = []

    def handle(request):
        seen.append((request, json.loads(request.content)))
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": "thinking...", "thought": True}, {"text": "We open at 9."}]
                        },
                        "finishReason": "STOP",
                    }
                ],
                "usageMetadata": {"promptTokenCount": 30, "candidatesTokenCount": 6},
            },
        )

    result = await GeminiChatClient(KEY, httpx.MockTransport(handle)).complete("Be brief.", TURNS, CFG)
    request, body = seen[0]
    assert (
        str(request.url).endswith("/models/m-1:generateContent") and request.headers["x-goog-api-key"] == KEY
    )
    assert body["systemInstruction"] == {"parts": [{"text": "Be brief."}]}
    assert [c["role"] for c in body["contents"]] == ["user", "model", "user"]
    assert body["generationConfig"] == {
        "temperature": 0.3,
        "maxOutputTokens": 256,
        "thinkingConfig": {"thinkingLevel": "low"},
    }
    assert (result.text, result.input_tokens, result.output_tokens) == ("We open at 9.", 30, 6)


async def test_gemini_stream_and_safety_block():
    chunk = lambda text, reason=None: {  # noqa: E731
        "candidates": [
            {"content": {"parts": [{"text": text}]}, **({"finishReason": reason} if reason else {})}
        ],
        "usageMetadata": {"promptTokenCount": 9, "candidatesTokenCount": 2},
    }
    client = GeminiChatClient(KEY, httpx.MockTransport(lambda r: sse(chunk("We "), chunk("open.", "STOP"))))
    events = await collect(client.stream("s", TURNS, CFG))
    assert "".join(e.text for e in events if isinstance(e, TextDelta)) == "We open."
    assert events[-1].finish_reason == "stop" and events[-1].input_tokens == 9

    blocked = GeminiChatClient(
        KEY, httpx.MockTransport(lambda r: sse({"promptFeedback": {"blockReason": "SAFETY"}}))
    )
    assert (await collect(blocked.stream("s", TURNS, CFG)))[-1].finish_reason == "refusal"


# ---------- xAI (OpenAI-compatible chat completions) ----------


async def test_xai_stream_with_usage():
    seen = []

    def handle(request):
        seen.append((request, json.loads(request.content)))
        return sse(
            {"choices": [{"delta": {"content": "Hi "}}]},
            {"choices": [{"delta": {"content": "there"}, "finish_reason": "stop"}]},
            {"choices": [], "usage": {"prompt_tokens": 12, "completion_tokens": 2}},
            "[DONE]",
        )

    events = await collect(XAIChatClient(KEY, httpx.MockTransport(handle)).stream("sys", TURNS, CFG))
    request, body = seen[0]
    assert str(request.url) == "https://api.x.ai/v1/chat/completions"
    assert (
        body["messages"][0] == {"role": "system", "content": "sys"}
        and body["stream_options"]["include_usage"]
    )
    assert events[-1].text == "Hi there" and events[-1].input_tokens == 12


# ---------- Anthropic (official SDK) ----------


def test_anthropic_claude5_uses_effort_and_fallbacks_without_temperature():
    client = AnthropicChatClient(KEY)
    resource, params = client._request("sys", TURNS, ChatSettings("claude-sonnet-5-5", 0.7, 512))
    assert resource is client._client.beta.messages
    assert params["fallbacks"] == "default" and params["betas"] == ["server-side-fallback-2026-07-01"]
    assert params["output_config"] == {"effort": "low"} and "temperature" not in json.dumps(
        params, default=str
    )
    assert params["system"] == "sys" and params["max_tokens"] == 512


def test_anthropic_haiku_keeps_temperature():
    client = AnthropicChatClient(KEY)
    resource, params = client._request("sys", TURNS, ChatSettings("claude-haiku-4-5", 0.2, 512))
    assert resource is client._client.messages
    assert params["extra_body"] == {"temperature": 0.2} and "fallbacks" not in params


async def test_gemini_drops_thinking_config_if_rejected():
    bodies = []

    def handle(request):
        body = json.loads(request.content)
        bodies.append(body)
        if "thinkingConfig" in body["generationConfig"]:
            return httpx.Response(
                400, json={"error": {"message": "Thinking level is not supported for this model."}}
            )
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "ok"}]}}]})

    result = await GeminiChatClient(KEY, httpx.MockTransport(handle)).complete("s", TURNS, CFG)
    assert result.text == "ok" and len(bodies) == 2
    assert (
        "thinkingConfig" not in bodies[1]["generationConfig"]
        and bodies[1]["generationConfig"]["temperature"] == 0.3
    )


async def test_stream_retries_temporary_errors_before_any_text():
    attempts = []

    def handle(request):
        attempts.append(1)
        if len(attempts) < 3:
            return httpx.Response(503, json={"error": {"message": "overloaded"}})
        return sse(
            {"candidates": [{"content": {"parts": [{"text": "Back online."}]}, "finishReason": "STOP"}]}
        )

    events = await collect(GeminiChatClient(KEY, httpx.MockTransport(handle)).stream("s", TURNS, CFG))
    assert len(attempts) == 3 and events[-1].text == "Back online."


async def test_stream_gives_up_after_repeated_errors():
    attempts = []

    def handle(request):
        attempts.append(1)
        return httpx.Response(503)

    with pytest.raises(LLMError) as exc:
        await collect(GeminiChatClient(KEY, httpx.MockTransport(handle)).stream("s", TURNS, CFG))
    assert exc.value.status == 503 and len(attempts) == 3
