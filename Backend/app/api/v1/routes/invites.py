"""Public invite links: see who invited you, then create your account."""

from fastapi import APIRouter, HTTPException, Request, status

from app.api.deps import DbSession
from app.core.config import settings
from app.schemas.auth import TokenResponse
from app.schemas.team import InviteAccept, InvitePreview
from app.services import auth as auth_service
from app.services import rate_limit
from app.services import team as team_service

router = APIRouter(prefix="/invites/{token}", tags=["invites"])


async def _limit(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    if await rate_limit.hit(f"invite-ip:{ip}", settings.invite_attempts_per_minute) is not None:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Please wait a minute.")


@router.get("", response_model=InvitePreview)
async def preview(token: str, request: Request, db: DbSession):
    await _limit(request)
    invite, tenant = await team_service.preview_invite(db, token)
    return InvitePreview(
        tenant_name=tenant.name, email=invite.email, role=invite.role, expires_at=invite.expires_at
    )


@router.post("/accept", response_model=TokenResponse)
async def accept(token: str, body: InviteAccept, request: Request, db: DbSession):
    """Creates the account with the invited email and role, and signs it in."""
    await _limit(request)
    user = await team_service.accept_invite(db, token, body.name, body.password)
    return auth_service.issue_token(user)
