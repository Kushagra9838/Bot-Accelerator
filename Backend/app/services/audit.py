"""Who changed what in the console. Recorded for every successful change by a super admin or tenant user."""

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import SessionLocal
from app.models import AuditEvent
from app.services.auth import Principal

logger = logging.getLogger(__name__)

_PREFIX = "/admin/tenants/{tenant_id}"

# (method, route) -> action. Routes not listed are recorded as "<method> <route>".
ACTIONS: dict[tuple[str, str], str] = {
    ("POST", "/admin/tenants"): "tenant.create",
    ("PATCH", _PREFIX): "tenant.update",
    ("DELETE", _PREFIX): "tenant.delete",
    ("PUT", f"{_PREFIX}/provider-keys/{{provider}}"): "provider_key.set",
    ("DELETE", f"{_PREFIX}/provider-keys/{{provider}}"): "provider_key.remove",
    ("POST", f"{_PREFIX}/bots"): "bot.create",
    ("PATCH", f"{_PREFIX}/bots/{{bot_id}}"): "bot.update",
    ("DELETE", f"{_PREFIX}/bots/{{bot_id}}"): "bot.delete",
    ("POST", f"{_PREFIX}/bots/{{bot_id}}/rotate-key"): "bot.rotate_public_key",
    ("POST", f"{_PREFIX}/bots/{{bot_id}}/documents"): "document.upload",
    ("DELETE", f"{_PREFIX}/bots/{{bot_id}}/documents/{{document_id}}"): "document.delete",
    ("POST", f"{_PREFIX}/bots/{{bot_id}}/documents/{{document_id}}/reprocess"): "document.reprocess",
    ("POST", f"{_PREFIX}/bots/{{bot_id}}/tools"): "tool.create",
    ("PATCH", f"{_PREFIX}/bots/{{bot_id}}/tools/{{tool_id}}"): "tool.update",
    ("DELETE", f"{_PREFIX}/bots/{{bot_id}}/tools/{{tool_id}}"): "tool.delete",
    ("POST", f"{_PREFIX}/bots/{{bot_id}}/tools/{{tool_id}}/rotate-secret"): "tool.rotate_secret",
    ("POST", f"{_PREFIX}/bots/{{bot_id}}/tools/{{tool_id}}/test"): "tool.test",
    ("POST", f"{_PREFIX}/bots/{{bot_id}}/api-keys"): "api_key.create",
    ("DELETE", f"{_PREFIX}/bots/{{bot_id}}/api-keys/{{key_id}}"): "api_key.revoke",
    ("POST", f"{_PREFIX}/invites"): "invite.create",
    ("DELETE", f"{_PREFIX}/invites/{{invite_id}}"): "invite.revoke",
    ("PATCH", f"{_PREFIX}/users/{{user_id}}"): "user.update",
    ("DELETE", f"{_PREFIX}/users/{{user_id}}"): "user.remove",
}

# Requests that don't change anything, even though they're POSTs.
SKIPPED = {f"{_PREFIX}/bots/{{bot_id}}/search"}


async def record(principal: Principal, method: str, route: str, path_params: dict[str, str]) -> None:
    """Stores one event in its own session. Never fails the request it describes."""
    if route in SKIPPED:
        return
    target = {k: v for k, v in path_params.items() if k != "tenant_id"}
    tenant_id = path_params.get("tenant_id")
    try:
        async with SessionLocal() as db:
            db.add(
                AuditEvent(
                    tenant_id=uuid.UUID(tenant_id) if tenant_id else None,
                    actor_type=principal.kind,
                    actor_id=principal.id,
                    actor_email=principal.email,
                    action=ACTIONS.get((method, route), f"{method.lower()} {route}")[:100],
                    target=target,
                )
            )
            await db.commit()
    except Exception:
        logger.exception("Couldn't record audit event %s %s", method, route)


async def list_events(db: AsyncSession, tenant_id: uuid.UUID, limit: int) -> list[AuditEvent]:
    rows = await db.scalars(
        select(AuditEvent)
        .where(AuditEvent.tenant_id == tenant_id)
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id)
        .limit(limit)
    )
    return list(rows)
