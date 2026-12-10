from fastapi import APIRouter, HTTPException, Request, status

from app.api.deps import Claims, CurrentAdmin, DbSession
from app.api.v1.routes.auth import limit_login
from app.schemas.auth import AdminRead, ChangePasswordRequest, LoginRequest, TokenResponse
from app.services import auth as auth_service
from app.services import token_blocklist

router = APIRouter(prefix="/admin/auth", tags=["admin-auth"])


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, request: Request, db: DbSession):
    """Sign in as the platform's super admin. Tenant users sign in at /tenant/auth/login."""
    await limit_login(request, body.email)
    try:
        admin = await auth_service.authenticate_admin(db, body.email, body.password)
    except auth_service.AuthError as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(e))
    return auth_service.issue_token(admin)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(claims: Claims, _admin: CurrentAdmin):
    """Revokes the token used for this request. Other sessions stay signed in."""
    await token_blocklist.revoke(claims.jti, claims.expires_at)


@router.get("/me", response_model=AdminRead)
async def me(admin: CurrentAdmin):
    return admin


@router.post("/change-password", response_model=TokenResponse)
async def change_password(body: ChangePasswordRequest, admin: CurrentAdmin, db: DbSession):
    """Changes the password and returns a fresh token; older tokens stop working."""
    try:
        await auth_service.change_password(db, admin, body.current_password, body.new_password)
    except auth_service.AuthError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    return auth_service.issue_token(admin)
