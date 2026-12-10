"""The embeddable chat widget: called straight from visitors' browsers with the bot's public key.

Everything here is public. The allowed-domains check stops other websites from embedding the bot
(browsers always send a truthful Origin), but scripts outside a browser can send any Origin, so the
widget is treated as anonymous: no user_id, no user-scoped tools, and strict rate and daily limits.
"""

from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError, NotFoundError
from app.models import Bot, Tenant, TenantStatus
from app.schemas.bot import BotConfig
from app.schemas.chat import WidgetConfig
from app.services.api_keys import KeyContext


class OriginNotAllowedError(AppError):
    status_code = 403


def origin_allowed(origin: str | None, allowed_domains: list[str]) -> bool:
    """Whether a browser Origin header ("https://shop.example.com") matches an allowed domain.

    "example.com" matches only that host, "*.example.com" matches its subdomains (not the apex), and
    an entry with a port ("localhost:3000") matches only that port. Entries without a port match the
    scheme's default port only.
    """
    if not origin:
        return False
    try:
        parts = urlsplit(origin)
        port = parts.port
    except ValueError:
        return False
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not host or parts.path not in ("", "/"):
        return False
    for entry in allowed_domains:
        name, _, entry_port = entry.partition(":")
        if (int(entry_port) if entry_port else None) != port:
            continue
        if name.startswith("*."):
            if host.endswith(name[1:]) and host != name[2:]:
                return True
        elif host == name:
            return True
    return False


async def authenticate(db: AsyncSession, public_key: str, origin: str | None) -> KeyContext:
    """Resolves a widget request to its bot, or raises if the key is unknown or the site isn't allowed."""
    row = (
        await db.execute(
            select(Bot, Tenant)
            .join(Tenant, Tenant.id == Bot.tenant_id)
            .where(Bot.public_key == public_key, Bot.deleted_at.is_(None), Tenant.deleted_at.is_(None))
        )
    ).first()
    if row is None:
        raise NotFoundError("Unknown widget key")
    bot, tenant = row
    if not origin_allowed(origin, BotConfig.model_validate(bot.config).embed.allowed_domains):
        raise OriginNotAllowedError("This website isn't allowed to use this chat widget.")
    return KeyContext(key=None, bot=bot, tenant=tenant)


def widget_config(ctx: KeyContext) -> WidgetConfig:
    """The bot's widget appearance from the admin console."""
    widget = BotConfig.model_validate(ctx.bot.config).widget
    return WidgetConfig(
        bot_name=ctx.bot.name,
        display_name=(widget.display_name or "").strip() or ctx.bot.name,
        welcome_message=widget.welcome_message,
        primary_color=widget.primary_color,
        avatar_url=str(widget.avatar_url) if widget.avatar_url else None,
        position=widget.position,
        active=ctx.bot.status == "active" and ctx.tenant.status != TenantStatus.SUSPENDED,
    )
