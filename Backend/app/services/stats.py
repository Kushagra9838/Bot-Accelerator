import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import Date, case, cast, func, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Bot,
    BotStatus,
    Conversation,
    Document,
    DocumentStatus,
    Message,
    MessageRole,
    Tenant,
    TenantStatus,
)
from app.schemas.stats import (
    BotCounts,
    DailyCount,
    DocumentCounts,
    PlatformStats,
    TenantCounts,
    TopBot,
)

TOP_BOTS = 5


def _count_if(condition):
    return func.count(case((condition, 1)))


async def platform_stats(db: AsyncSession, *, days: int, tenant_id: uuid.UUID | None = None) -> PlatformStats:
    """Platform-wide numbers, or one tenant's when `tenant_id` is given."""
    in_tenant = (lambda column: column == tenant_id) if tenant_id else (lambda column: true())
    # Tenant deletion soft-deletes its bots too, so "live bot" covers both.
    live_bot_ids = select(Bot.id).where(Bot.deleted_at.is_(None), in_tenant(Bot.tenant_id))

    tenants = (
        await db.execute(
            select(
                func.count(),
                _count_if(Tenant.status == TenantStatus.ACTIVE),
                _count_if(Tenant.status == TenantStatus.SUSPENDED),
            ).where(Tenant.deleted_at.is_(None), in_tenant(Tenant.id))
        )
    ).one()
    bots = (
        await db.execute(
            select(func.count(), _count_if(Bot.status == BotStatus.ACTIVE)).where(
                Bot.deleted_at.is_(None), in_tenant(Bot.tenant_id)
            )
        )
    ).one()
    documents = (
        await db.execute(
            select(
                func.count(),
                _count_if(Document.status == DocumentStatus.READY),
                _count_if(Document.status == DocumentStatus.FAILED),
            ).where(Document.bot_id.in_(live_bot_ids))
        )
    ).one()
    conversations, messages = (
        await db.execute(
            select(func.count(), func.coalesce(func.sum(Conversation.message_count), 0)).where(
                Conversation.bot_id.in_(live_bot_ids)
            )
        )
    ).one()

    today = datetime.now(UTC).date()
    start = today - timedelta(days=days - 1)
    since = datetime(start.year, start.month, start.day, tzinfo=UTC)
    recent = (
        Message.role == MessageRole.USER,
        Message.created_at >= since,
        Message.bot_id.in_(live_bot_ids),
    )

    day = cast(func.timezone("UTC", Message.created_at), Date)
    per_day = dict((await db.execute(select(day, func.count()).where(*recent).group_by(day))).all())

    top = (
        await db.execute(
            select(Bot.id, Bot.name, Tenant.id, Tenant.name, func.count(Message.id).label("n"))
            .join(Bot, Bot.id == Message.bot_id)
            .join(Tenant, Tenant.id == Bot.tenant_id)
            .where(*recent)
            .group_by(Bot.id, Tenant.id)
            .order_by(func.count(Message.id).desc(), Bot.name)
            .limit(TOP_BOTS)
        )
    ).all()

    return PlatformStats(
        tenants=TenantCounts(total=tenants[0], active=tenants[1], suspended=tenants[2]),
        bots=BotCounts(total=bots[0], active=bots[1]),
        documents=DocumentCounts(total=documents[0], ready=documents[1], failed=documents[2]),
        conversations=conversations,
        messages=messages,
        messages_by_day=[
            DailyCount(date=d, count=per_day.get(d, 0))
            for d in (start + timedelta(days=i) for i in range(days))
        ],
        top_bots=[
            TopBot(bot_id=b_id, bot_name=b_name, tenant_id=t_id, tenant_name=t_name, messages=n)
            for b_id, b_name, t_id, t_name, n in top
        ],
    )
