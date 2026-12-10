"""Sign-in for the console: tenant users here, the super admin at /admin/auth. Shared session endpoints."""

from fastapi import APIRouter, HTTPException, Request, status

from app.api.deps import Claims, CurrentPrincipal, DbSession
from app.core.config import settings
from app.models import Admin, Tenant, TenantUser
from app.schemas.auth import ChangePasswordRequest, LoginRequest, TokenResponse
from app.schemas.team import Me
from app.services import auth as auth_service
from app.services import rate_limit, token_blocklist

router = APIRouter(tags=["auth"])


async def limit_login(request: Request, email: str) -> None:
    """Slows down password guessing: per email (one account) and per IP (many accounts)."""
    ip = request.client.host if request.client else "unknown"
    for bucket, limit in (
        # IP first, so every attempt counts against it, even ones refused for the email.
        (f"login-ip:{ip}", settings.login_attempts_per_minute_per_ip),
        (f"login-email:{email.lower()}", settings.login_attempts_per_minute),
    ):
        retry_after = await rate_limit.hit(bucket, limit)
        if retry_after is not None:
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "Too many sign-in attempts. Please wait a minute and try again.",
                headers={"Retry-After": str(retry_after)},
            )


@router.post("/tenant/auth/login", response_model=TokenResponse)
async def tenant_login(body: LoginRequest, request: Request, db: DbSession):
    """Sign in as a tenant user."""
    await limit_login(request, body.email)
    try:
        user = await auth_service.authenticate_tenant_user(db, body.email, body.password)
    except auth_service.AuthError as e:
        code = (
            status.HTTP_403_FORBIDDEN
            if str(e) == auth_service.SUSPENDED_MESSAGE
            else status.HTTP_401_UNAUTHORIZED
        )
        raise HTTPException(code, str(e))
    return auth_service.issue_token(user)


@router.get("/auth/me", response_model=Me)
async def me(principal: CurrentPrincipal, db: DbSession):
    """Who is signed in, for either kind of console user."""
    tenant_name = None
    if principal.tenant_id:
        tenant_name = (await db.get(Tenant, principal.tenant_id)).name
    return Me(
        kind=principal.kind,
        id=principal.id,
        email=principal.email,
        name=principal.name,
        tenant_id=principal.tenant_id,
        tenant_name=tenant_name,
        role=principal.role,
    )


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(claims: Claims, _principal: CurrentPrincipal):
    """Revokes the token used for this request. Other sessions stay signed in."""
    await token_blocklist.revoke(claims.jti, claims.expires_at)


@router.post("/auth/change-password", response_model=TokenResponse)
async def change_password(body: ChangePasswordRequest, principal: CurrentPrincipal, db: DbSession):
    """Changes the password and returns a fresh token; older tokens stop working."""
    account = await db.get(Admin if principal.is_admin else TenantUser, principal.id)
    try:
        await auth_service.change_password(db, account, body.current_password, body.new_password)
    except auth_service.AuthError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    return auth_service.issue_token(account)
