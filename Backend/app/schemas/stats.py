import uuid
from datetime import date

from pydantic import BaseModel


class TenantCounts(BaseModel):
    total: int
    active: int
    suspended: int


class BotCounts(BaseModel):
    total: int
    active: int


class DocumentCounts(BaseModel):
    total: int
    ready: int
    failed: int


class DailyCount(BaseModel):
    date: date
    count: int


class TopBot(BaseModel):
    bot_id: uuid.UUID
    bot_name: str
    tenant_id: uuid.UUID
    tenant_name: str
    messages: int


class PlatformStats(BaseModel):
    """Platform-wide totals for the admin dashboard. Deleted tenants and bots are excluded."""

    tenants: TenantCounts
    bots: BotCounts
    documents: DocumentCounts
    conversations: int
    messages: int
    # Visitor messages per UTC day, oldest first, zero-filled for the last `days` days.
    messages_by_day: list[DailyCount]
    # Bots with the most visitor messages over the same window.
    top_bots: list[TopBot]
