import uuid
from dataclasses import dataclass
from typing import Annotated

import jwt
from arq import ArqRedis
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import Admin
from app.services import token_blocklist

bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[AsyncSession, Depends(get_db)]

_unauthorized = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Invalid or expired token",
    headers={"WWW-Authenticate": "Bearer"},
)


@dataclass(frozen=True)
class TokenClaims:
    admin_id: uuid.UUID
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
        if payload.get("type") != "admin":
            raise _unauthorized
        claims = TokenClaims(
            admin_id=uuid.UUID(payload["sub"]),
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


async def get_current_admin(db: DbSession, claims: Claims) -> Admin:
    admin = await db.get(Admin, claims.admin_id)
    if admin is None or not admin.is_active:
        raise _unauthorized
    if claims.issued_at < int(admin.password_changed_at.timestamp()):
        raise _unauthorized
    return admin


CurrentAdmin = Annotated[Admin, Depends(get_current_admin)]


def get_queue(request: Request) -> ArqRedis:
    """Background job queue (arq). Overridden in tests."""
    return request.app.state.arq


Queue = Annotated[ArqRedis, Depends(get_queue)]
