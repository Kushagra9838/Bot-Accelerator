"""Tools: endpoints on a client's own backend that a bot can call while answering.

Security model
- The model only *proposes* a call (tool name + arguments). We check the name against the bot's
  enabled tools and the arguments against the tool's JSON Schema, then make the request
  ourselves. The model never sees URLs or secrets.
- Who the user is comes from the conversation (`context.user_id`), never from the model, so a
  manipulated model can't fetch another user's data as long as the endpoint filters by it.
- Every request is signed: X-Bot-Signature = "v1=" + hex HMAC-SHA256(secret, f"{timestamp}.{body}").
- Requests only go to public HTTPS addresses. We resolve the host ourselves, reject private and
  reserved ranges, then connect to the vetted IP (so DNS can't change between check and connect).
  No redirects, no proxies from the environment, a hard timeout and a response size cap.
- Tool output is passed to the model as data in the provider's tool-result format, truncated.
"""

import asyncio
import hashlib
import hmac
import ipaddress
import json
import logging
import secrets
import socket
import time
import uuid
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import httpx
from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.crypto import get_secret_box
from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.db.session import SessionLocal
from app.models import Bot, BotTool, Conversation, ToolCallLog
from app.schemas.tool import ToolCreate, ToolUpdate
from app.services import llm, rate_limit
from app.services.auth import Principal
from app.services.bots import get_bot

logger = logging.getLogger(__name__)

SECRET_PREFIX = "whsec_"
USER_AGENT = "BotPlatform-Tools/1.0"
_MAX_ARGUMENT_BYTES = 8_192

# ---------- input schema validation ----------

# A portable subset of JSON Schema that every provider accepts. No $ref, no remote schemas.
_SCHEMA_KEYWORDS = {
    "type",
    "title",
    "description",
    "properties",
    "required",
    "additionalProperties",
    "items",
    "enum",
    "default",
    "format",
    "pattern",
    "minLength",
    "maxLength",
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "minItems",
    "maxItems",
}
_SCHEMA_TYPES = {"string", "number", "integer", "boolean", "array", "object"}
_MAX_SCHEMA_BYTES = 16_384
_MAX_SCHEMA_DEPTH = 6


def _check_schema_node(node: Any, path: str, depth: int) -> None:
    if depth > _MAX_SCHEMA_DEPTH:
        raise InvalidInputError(f"input_schema is nested too deeply (at {path})")
    if not isinstance(node, dict):
        raise InvalidInputError(f"{path} must be a JSON object")
    unsupported = sorted(set(node) - _SCHEMA_KEYWORDS)
    if unsupported:
        raise InvalidInputError(f"{path} uses unsupported keyword(s): {', '.join(unsupported)}")
    if "type" in node and node["type"] not in _SCHEMA_TYPES:
        raise InvalidInputError(f"{path}.type must be one of: {', '.join(sorted(_SCHEMA_TYPES))}")
    if "additionalProperties" in node and not isinstance(node["additionalProperties"], bool):
        raise InvalidInputError(f"{path}.additionalProperties must be true or false")
    properties = node.get("properties", {})
    if not isinstance(properties, dict):
        raise InvalidInputError(f"{path}.properties must be a JSON object")
    for name, child in properties.items():
        _check_schema_node(child, f"{path}.properties.{name}", depth + 1)
    if "items" in node:
        _check_schema_node(node["items"], f"{path}.items", depth + 1)


def validate_input_schema(schema: dict[str, Any]) -> dict[str, Any]:
    if schema.get("type") != "object":
        raise InvalidInputError('input_schema must have "type": "object"')
    if len(json.dumps(schema)) > _MAX_SCHEMA_BYTES:
        raise InvalidInputError(f"input_schema must be at most {_MAX_SCHEMA_BYTES} bytes")
    _check_schema_node(schema, "input_schema", 0)
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as e:
        raise InvalidInputError(f"input_schema is not valid JSON Schema: {e.message}")
    return schema


# ---------- destination checks (SSRF) ----------


class BlockedDestination(Exception):
    pass


def _is_public(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


def validate_url(url: str) -> str:
    """Checks a tool URL when it's saved. Addresses are checked again on every call."""
    parts = urlsplit(url)
    schemes = {"https", "http"} if settings.tools_allow_private_urls else {"https"}
    if parts.scheme not in schemes:
        raise InvalidInputError("url must start with https://")
    if not parts.hostname or parts.username or parts.password:
        raise InvalidInputError("url must look like https://api.example.com/path (no credentials)")
    if parts.fragment:
        raise InvalidInputError("url must not contain a #fragment")
    if "://" in url[len(parts.scheme) + 3 :] or any(c.isspace() for c in url):
        raise InvalidInputError("url must be a single URL without spaces")
    try:
        parts.port  # noqa: B018 - raises ValueError for an invalid port
    except ValueError:
        raise InvalidInputError("url has an invalid port")
    if not settings.tools_allow_private_urls:
        if parts.hostname == "localhost" or parts.hostname.endswith((".localhost", ".local", ".internal")):
            raise InvalidInputError("url must be a public address")
        try:
            literal = ipaddress.ip_address(parts.hostname)
        except ValueError:
            literal = None
        if literal is not None and not _is_public(literal):
            raise InvalidInputError("url must be a public address")
    return url


async def _resolve(host: str, port: int) -> list[str]:
    infos = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return [info[4][0] for info in infos]


async def _vetted_address(host: str, port: int) -> str:
    """An address for host that is safe to connect to. Every resolved address must be public."""
    try:
        addresses = [ipaddress.ip_address(a.split("%", 1)[0]) for a in await _resolve(host, port)]
    except OSError, ValueError:
        raise BlockedDestination("host could not be resolved")
    if not addresses:
        raise BlockedDestination("host could not be resolved")
    if not settings.tools_allow_private_urls and not all(_is_public(a) for a in addresses):
        raise BlockedDestination("host resolves to a private or reserved address")
    return str(addresses[0])


# ---------- making a call ----------


def generate_secret() -> str:
    return SECRET_PREFIX + secrets.token_urlsafe(32)


def sign(secret: str, timestamp: int, body: bytes) -> str:
    mac = hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()
    return f"v1={mac}"


@dataclass(frozen=True)
class ToolDef:
    """What's needed to offer and call one tool, detached from the database session."""

    id: uuid.UUID
    name: str
    description: str
    input_schema: dict[str, Any]
    url: str
    timeout_seconds: int
    secret: str = field(repr=False)


@dataclass
class CallOutcome:
    status: str  # ok | error | timeout | blocked | invalid_arguments | rate_limited | unknown_tool
    content: str  # what the model sees
    is_error: bool
    http_status: int | None = None
    latency_ms: int | None = None
    response_bytes: int | None = None
    error: str | None = None  # for logs and admins; never contains the secret


def _failure(status: str, content: str, error: str | None = None, **extra) -> CallOutcome:
    return CallOutcome(status, content, True, error=(error or content)[:300], **extra)


class _TooLarge(Exception):
    pass


async def _read_capped(response: httpx.Response, limit: int) -> bytes:
    if int(response.headers.get("content-length") or 0) > limit:
        raise _TooLarge
    chunks, size = [], 0
    async for chunk in response.aiter_bytes():
        size += len(chunk)
        if size > limit:
            raise _TooLarge
        chunks.append(chunk)
    return b"".join(chunks)


def _model_text(raw: bytes) -> str:
    text = raw.decode("utf-8", errors="replace")
    try:
        text = json.dumps(json.loads(text), ensure_ascii=False, separators=(",", ":"))
    except ValueError:
        pass
    limit = settings.tool_result_max_chars
    return text if len(text) <= limit else text[:limit] + " …[truncated]"


def _http_client(timeout: float) -> httpx.AsyncClient:
    """Separate so tests can swap the transport."""
    return httpx.AsyncClient(
        timeout=httpx.Timeout(timeout, connect=min(timeout, 5.0)), follow_redirects=False, trust_env=False
    )


async def invoke(tool: ToolDef, arguments: dict[str, Any] | None, context: dict[str, Any]) -> CallOutcome:
    """Validates the arguments and POSTs a signed request to the tool's endpoint."""
    if arguments is None:
        return _failure("invalid_arguments", "Invalid arguments: expected a JSON object.")
    if len(json.dumps(arguments)) > _MAX_ARGUMENT_BYTES:
        return _failure("invalid_arguments", "Invalid arguments: too large.")
    error = next(Draft202012Validator(tool.input_schema).iter_errors(arguments), None)
    if error is not None:
        where = "/".join(str(p) for p in error.path)
        message = f"{where}: {error.message}" if where else error.message
        return _failure("invalid_arguments", f"Invalid arguments: {message[:200]}")

    body = json.dumps(
        {"tool": tool.name, "arguments": arguments, "context": context}, separators=(",", ":")
    ).encode()
    parts = urlsplit(tool.url)
    port = parts.port or (443 if parts.scheme == "https" else 80)
    started = time.monotonic()

    def elapsed() -> int:
        return int((time.monotonic() - started) * 1000)

    try:
        address = await _vetted_address(parts.hostname, port)
    except BlockedDestination as e:
        logger.warning("Blocked tool call to %s for tool %s: %s", parts.hostname, tool.id, e)
        return _failure("blocked", "The tool is unavailable right now.", str(e))

    netloc = f"[{address}]:{port}" if ":" in address else f"{address}:{port}"
    target = urlunsplit((parts.scheme, netloc, parts.path or "/", parts.query, ""))
    timestamp = int(time.time())
    headers = {
        "Host": parts.netloc,
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
        "X-Bot-Request-Id": str(context.get("request_id", "")),
        "X-Bot-Timestamp": str(timestamp),
        "X-Bot-Signature": sign(tool.secret, timestamp, body),
    }
    try:
        async with asyncio.timeout(tool.timeout_seconds), _http_client(tool.timeout_seconds) as client:
            async with client.stream(
                "POST",
                target,
                content=body,
                headers=headers,
                # TLS: send SNI and verify the certificate for the real hostname, not the IP.
                extensions={"sni_hostname": parts.hostname},
            ) as response:
                raw = await _read_capped(response, settings.tool_response_max_bytes)
    except TimeoutError, httpx.TimeoutException:
        return _failure(
            "timeout",
            "The tool took too long to respond.",
            f"timed out after {tool.timeout_seconds}s",
            latency_ms=elapsed(),
        )
    except _TooLarge:
        return _failure(
            "error",
            "The tool's response was too large.",
            f"response larger than {settings.tool_response_max_bytes} bytes",
            latency_ms=elapsed(),
        )
    except httpx.HTTPError as e:
        return _failure(
            "error",
            "The tool is unavailable right now.",
            f"connection failed ({type(e).__name__})",
            latency_ms=elapsed(),
        )

    code = response.status_code
    extra = {"http_status": code, "latency_ms": elapsed(), "response_bytes": len(raw)}
    if 200 <= code < 300:
        return CallOutcome("ok", _model_text(raw) or "{}", False, **extra)
    if 300 <= code < 400:
        return _failure(
            "blocked", "The tool is unavailable right now.", "redirects are not followed", **extra
        )
    if 400 <= code < 500:
        # Client errors usually explain themselves ("order not found"), which helps the model answer.
        detail = _model_text(raw)[:1_000]
        return _failure(
            "error", f"The tool returned an error (HTTP {code}): {detail}", f"HTTP {code}", **extra
        )
    return _failure("error", "The tool is unavailable right now.", f"HTTP {code}", **extra)


# ---------- tools in a conversation ----------


@dataclass
class ToolBox:
    """The tools offered for one reply, plus the trusted context sent with each call."""

    tenant_id: uuid.UUID
    bot_id: uuid.UUID
    conversation_id: uuid.UUID
    tools: dict[str, ToolDef]
    context: dict[str, Any]

    @property
    def specs(self) -> list[llm.ToolSpec]:
        return [llm.ToolSpec(t.name, t.description, t.input_schema) for t in self.tools.values()]


def _aad(tool_id: uuid.UUID) -> bytes:
    return f"bot_tool_secret:{tool_id}".encode()


def _definition(tool: BotTool) -> ToolDef:
    return ToolDef(
        id=tool.id,
        name=tool.name,
        description=tool.description,
        input_schema=tool.input_schema,
        url=tool.url,
        timeout_seconds=tool.timeout_seconds,
        secret=get_secret_box().decrypt(tool.secret_ciphertext, _aad(tool.id)),
    )


async def load_toolbox(
    db: AsyncSession, bot: Bot, conversation: Conversation
) -> tuple[ToolBox | None, list[str]]:
    """The bot's enabled tools for this conversation, plus the descriptions of tools held back.

    Tools that need a user are left out when the conversation has none (e.g. widget visitors), so the
    model never sees or calls them. Their descriptions are returned so the model can be told those
    requests need the user to sign in, instead of guessing an answer.
    """
    rows = list(
        await db.scalars(
            select(BotTool).where(BotTool.bot_id == bot.id, BotTool.enabled.is_(True)).order_by(BotTool.name)
        )
    )
    user_id = conversation.external_user_id
    held_back = [t.description for t in rows if t.requires_user and not user_id]
    tools = {t.name: _definition(t) for t in rows if user_id or not t.requires_user}
    if not tools:
        return None, held_back
    context = {
        "tenant_id": str(bot.tenant_id),
        "bot_id": str(bot.id),
        "conversation_id": str(conversation.id),
        "user_id": user_id,
    }
    return ToolBox(bot.tenant_id, bot.id, conversation.id, tools, context), held_back


def _logged_arguments(arguments: dict[str, Any] | None) -> dict[str, Any] | None:
    if arguments is not None and len(json.dumps(arguments)) > _MAX_ARGUMENT_BYTES:
        return {"_omitted": "too large"}
    return arguments


async def run_calls(box: ToolBox, calls: list[llm.ToolCall]) -> tuple[list[llm.ToolResult], list[uuid.UUID]]:
    """Runs one step's tool calls in parallel. Returns the results (in call order) and log ids.

    Never raises for a failing tool: the model gets an error result and can still answer.
    """

    async def run(index: int, call: llm.ToolCall) -> CallOutcome:
        if index >= settings.tool_max_calls_per_round:
            return _failure(
                "rate_limited", f"Too many tool calls at once (at most {settings.tool_max_calls_per_round})."
            )
        tool = box.tools.get(call.name)
        if tool is None:
            return _failure(
                "unknown_tool", "There is no tool with that name.", f"unknown tool {call.name[:64]!r}"
            )
        if await rate_limit.hit(f"tools:{box.bot_id}", settings.tool_calls_per_minute):
            return _failure("rate_limited", "Tool rate limit reached. Answer without it.")
        return await invoke(tool, call.arguments, box.context | {"request_id": str(uuid.uuid4())})

    outcomes = await asyncio.gather(*(run(i, c) for i, c in enumerate(calls)))
    logs = [
        ToolCallLog(
            id=uuid.uuid4(),
            tenant_id=box.tenant_id,
            bot_id=box.bot_id,
            tool_id=tool.id if (tool := box.tools.get(call.name)) else None,
            conversation_id=box.conversation_id,
            tool_name=call.name[:64],
            arguments=_logged_arguments(call.arguments),
            status=o.status,
            http_status=o.http_status,
            latency_ms=o.latency_ms,
            response_bytes=o.response_bytes,
            error=o.error,
        )
        for call, o in zip(calls, outcomes, strict=True)
    ]
    log_ids = [log.id for log in logs]
    try:
        async with SessionLocal() as db:
            db.add_all(logs)
            await db.commit()
    except Exception:
        logger.warning("Couldn't record tool calls for bot %s", box.bot_id, exc_info=True)
        log_ids = []
    results = [
        llm.ToolResult(call.id, call.name, o.content, o.is_error)
        for call, o in zip(calls, outcomes, strict=True)
    ]
    return results, log_ids


# ---------- admin CRUD ----------


async def _get(db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID, tool_id: uuid.UUID) -> BotTool:
    await get_bot(db, tenant_id, bot_id)
    tool = await db.scalar(select(BotTool).where(BotTool.id == tool_id, BotTool.bot_id == bot_id))
    if tool is None:
        raise NotFoundError("Tool not found")
    return tool


async def _commit_unique_name(db: AsyncSession) -> None:
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise ConflictError("This bot already has a tool with that name")


async def list_tools(db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID) -> list[BotTool]:
    await get_bot(db, tenant_id, bot_id)
    return list(await db.scalars(select(BotTool).where(BotTool.bot_id == bot_id).order_by(BotTool.name)))


async def get_tool(db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID, tool_id: uuid.UUID) -> BotTool:
    return await _get(db, tenant_id, bot_id, tool_id)


async def create_tool(
    db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID, data: ToolCreate, by: Principal
) -> tuple[BotTool, str]:
    """Returns the tool and its signing secret. The secret can't be retrieved again, only rotated."""
    await get_bot(db, tenant_id, bot_id)
    count = await db.scalar(select(func.count()).select_from(BotTool).where(BotTool.bot_id == bot_id))
    if count >= settings.max_tools_per_bot:
        raise ConflictError(f"A bot can have at most {settings.max_tools_per_bot} tools")
    tool_id = uuid.uuid4()
    secret = generate_secret()
    tool = BotTool(
        id=tool_id,
        tenant_id=tenant_id,
        bot_id=bot_id,
        name=data.name,
        description=data.description,
        input_schema=validate_input_schema(data.input_schema),
        url=validate_url(data.url),
        timeout_seconds=data.timeout_seconds,
        requires_user=data.requires_user,
        enabled=data.enabled,
        secret_ciphertext=get_secret_box().encrypt(secret, _aad(tool_id)),
        **by.stamp("created_by"),
    )
    db.add(tool)
    await _commit_unique_name(db)
    await db.refresh(tool)
    return tool, secret


async def update_tool(
    db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID, tool_id: uuid.UUID, data: ToolUpdate
) -> BotTool:
    tool = await _get(db, tenant_id, bot_id, tool_id)
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    if "input_schema" in changes:
        validate_input_schema(changes["input_schema"])
    if "url" in changes:
        validate_url(changes["url"])
    for name, value in changes.items():
        setattr(tool, name, value)
    await _commit_unique_name(db)
    await db.refresh(tool)
    return tool


async def rotate_secret(
    db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID, tool_id: uuid.UUID
) -> tuple[BotTool, str]:
    """Issues a new signing secret. Requests are signed with it immediately."""
    tool = await _get(db, tenant_id, bot_id, tool_id)
    secret = generate_secret()
    tool.secret_ciphertext = get_secret_box().encrypt(secret, _aad(tool.id))
    await db.commit()
    await db.refresh(tool)
    return tool, secret


async def delete_tool(db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID, tool_id: uuid.UUID) -> None:
    tool = await _get(db, tenant_id, bot_id, tool_id)
    await db.delete(tool)
    await db.commit()


async def try_tool(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    bot_id: uuid.UUID,
    tool_id: uuid.UUID,
    arguments: dict[str, Any],
    user_id: str | None,
) -> CallOutcome:
    """Calls the endpoint as a chat would, with context.test = true. Nothing is logged."""
    tool = await _get(db, tenant_id, bot_id, tool_id)
    context = {
        "tenant_id": str(tenant_id),
        "bot_id": str(bot_id),
        "conversation_id": None,
        "user_id": user_id,
        "request_id": str(uuid.uuid4()),
        "test": True,
    }
    return await invoke(_definition(tool), arguments, context)


async def list_calls(
    db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID, limit: int
) -> list[ToolCallLog]:
    await get_bot(db, tenant_id, bot_id)
    rows = await db.scalars(
        select(ToolCallLog)
        .where(ToolCallLog.bot_id == bot_id)
        .order_by(ToolCallLog.created_at.desc())
        .limit(limit)
    )
    return list(rows)


async def reencrypt_all(db: AsyncSession) -> int:
    """Re-encrypts signing secrets not under the active master key. Returns the count."""
    box = get_secret_box()
    count = 0
    for tool in await db.scalars(select(BotTool)):
        if box.key_id_of(tool.secret_ciphertext) == box.active_key_id:
            continue
        aad = _aad(tool.id)
        tool.secret_ciphertext = box.encrypt(box.decrypt(tool.secret_ciphertext, aad), aad)
        count += 1
    await db.commit()
    return count
