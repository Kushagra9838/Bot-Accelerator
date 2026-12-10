import uuid
from dataclasses import dataclass
from typing import Annotated

import jwt
from arq import ArqRedis
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import decode_access_token, session_version
from app.db.session import get_db
from app.models import Admin, Tenant, TenantStatus, TenantUser
from app.services import api_keys, audit, auth, token_blocklist
from app.services.api_keys import KeyContext
from app.services.auth import Principal

bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[AsyncSession, Depends(get_db)]

_unauthorized = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Invalid or expired token",
    headers={"WWW-Authenticate": "Bearer"},
)


@dataclass(frozen=True)
class TokenClaims:
    subject: uuid.UUID
    token_type: str  # "admin" | "tenant"
    session_version: int
    issued_at: int
    expires_at: int
    jti: str


async def get_token_claims(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> TokenClaims:
    if credentials is None:
        raise _unauthorized
    try:
        payload = decode_access_token(credentials.credentials)
        if payload.get("type") not in ("admin", "tenant"):
            raise _unauthorized
        claims = TokenClaims(
            subject=uuid.UUID(payload["sub"]),
            token_type=payload["type"],
            session_version=int(payload["sv"]),
            issued_at=int(payload["iat"]),
            expires_at=int(payload["exp"]),
            jti=str(payload["jti"]),
        )
    except jwt.InvalidTokenError, KeyError, ValueError, TypeError:
        raise _unauthorized
    if await token_blocklist.is_revoked(claims.jti):
        raise _unauthorized
    return claims


Claims = Annotated[TokenClaims, Depends(get_token_claims)]


async def get_principal(request: Request, db: DbSession, claims: Claims) -> Principal:
    """The signed-in super admin or tenant user, checked against the database on every request
    (so deactivation, role changes and suspensions apply immediately)."""
    if claims.token_type == "admin":
        admin = await db.get(Admin, claims.subject)
        if (
            admin is None
            or not admin.is_active
            or claims.session_version != session_version(admin.password_changed_at)
        ):
            raise _unauthorized
        principal = Principal.of_admin(admin)
    else:
        row = (
            await db.execute(
                select(TenantUser, Tenant)
                .join(Tenant, Tenant.id == TenantUser.tenant_id)
                .where(TenantUser.id == claims.subject, Tenant.deleted_at.is_(None))
            )
        ).first()
        if row is None:
            raise _unauthorized
        user, tenant = row
        if not user.is_active or claims.session_version != session_version(user.password_changed_at):
            raise _unauthorized
        if tenant.status == TenantStatus.SUSPENDED:
            raise HTTPException(status.HTTP_403_FORBIDDEN, auth.SUSPENDED_MESSAGE)
        principal = Principal.of_user(user)
    request.state.principal = principal  # read by audit_changes
    return principal


CurrentPrincipal = Annotated[Principal, Depends(get_principal)]


async def get_current_admin(db: DbSession, principal: CurrentPrincipal) -> Admin:
    """Super admin only: managing tenants and platform-wide data."""
    if not principal.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the platform admin can do this")
    return await db.get(Admin, principal.id)


CurrentAdmin = Annotated[Admin, Depends(get_current_admin)]


def _same_tenant(principal: Principal, tenant_id: uuid.UUID) -> bool:
    return principal.is_admin or principal.tenant_id == tenant_id


async def require_tenant_access(tenant_id: uuid.UUID, principal: CurrentPrincipal) -> Principal:
    """The super admin (for support) or any user of this tenant."""
    if not _same_tenant(principal, tenant_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")  # don't reveal other tenants
    return principal


async def require_tenant_manager(tenant_id: uuid.UUID, principal: CurrentPrincipal) -> Principal:
    """The super admin or an owner of this tenant: team management."""
    if not _same_tenant(principal, tenant_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")
    if not (principal.is_admin or principal.is_owner):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the tenant's owners can do this")
    return principal


async def require_tenant_owner(tenant_id: uuid.UUID, principal: CurrentPrincipal) -> Principal:
    """An owner of this tenant, and nobody else: provider keys are the tenant's own (and its bill)."""
    if not _same_tenant(principal, tenant_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")
    if not principal.is_owner:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the tenant's owners can manage provider keys")
    return principal


TenantAccess = Annotated[Principal, Depends(require_tenant_access)]
TenantManager = Annotated[Principal, Depends(require_tenant_manager)]
TenantOwner = Annotated[Principal, Depends(require_tenant_owner)]

_READ_METHODS = {"GET", "HEAD", "OPTIONS"}


async def audit_changes(request: Request):
    """Records each successful change in the activity log, with who made it. Failed requests
    (exceptions raised in the endpoint) aren't recorded."""
    yield
    principal = getattr(request.state, "principal", None)
    route = request.scope.get("route")
    if request.method in _READ_METHODS or principal is None or route is None:
        return
    path = route.path.removeprefix(settings.api_v1_prefix)
    await audit.record(principal, request.method, path, dict(request.path_params))


Audited = Depends(audit_changes, scope="function")


_client_bearer = HTTPBearer(auto_error=False, description="The bot's secret API key (sk_...)")


async def get_key_context(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_client_bearer)],
) -> KeyContext:
    """Authenticates a client app by its bot API key."""
    ctx = await api_keys.authenticate(db, credentials.credentials) if credentials else None
    if ctx is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked API key",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return ctx


ClientKey = Annotated["KeyContext", Depends(get_key_context)]


def get_queue(request: Request) -> ArqRedis:
    """Background job queue (arq). Overridden in tests."""
    return request.app.state.arq


Queue = Annotated[ArqRedis, Depends(get_queue)]
