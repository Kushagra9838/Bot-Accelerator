from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models import Admin
from app.schemas.auth import TokenResponse

# Verified against when the email is unknown, so response time doesn't reveal
# which emails exist.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


class AuthError(Exception):
    pass


async def authenticate_admin(db: AsyncSession, email: str, password: str) -> Admin:
    admin = await db.scalar(select(Admin).where(Admin.email == email.lower()))
    if admin is None:
        verify_password(password, _DUMMY_HASH)
        raise AuthError("Invalid email or password")
    if not verify_password(password, admin.password_hash) or not admin.is_active:
        raise AuthError("Invalid email or password")
    return admin


def issue_token(admin: Admin) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(str(admin.id)),
        expires_in=settings.access_token_expire_minutes * 60,
    )


async def change_password(db: AsyncSession, admin: Admin, current_password: str, new_password: str) -> None:
    if not verify_password(current_password, admin.password_hash):
        raise AuthError("Current password is incorrect")
    if current_password == new_password:
        raise AuthError("New password must differ from the current one")
    admin.password_hash = hash_password(new_password)
    admin.password_changed_at = datetime.now(UTC)
    await db.commit()
