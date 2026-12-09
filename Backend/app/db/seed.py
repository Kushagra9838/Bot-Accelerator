import logging

from sqlalchemy import func, select

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Admin

logger = logging.getLogger(__name__)


async def seed_default_admin() -> None:
    """Create the default admin from settings if no admin exists yet."""
    async with SessionLocal() as db:
        if await db.scalar(select(func.count()).select_from(Admin)):
            return
        db.add(
            Admin(email=settings.admin_email.lower(), password_hash=hash_password(settings.admin_password))
        )
        await db.commit()
        logger.warning(
            "Seeded default admin %s — change its password after first login", settings.admin_email
        )
