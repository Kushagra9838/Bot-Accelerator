"""Public API for the embeddable chat widget, called from visitors' browsers with the bot's public key.

Requests must come from one of the bot's allowed domains (checked against the Origin header). Visitors
are anonymous: no user_id is ever set, so tools that need a signed-in user are never offered here.
"""

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.api.deps import DbSession
from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError
from app.models import Conversation, ConversationChannel, Message
from app.schemas.bot import BotConfig
from app.schemas.chat import MessageRead, VisitorId, WidgetChatRequest, WidgetConfig
from app.services import chat as chat_service
from app.services import rate_limit
from app.services import widget as widget_service
from app.services.api_keys import KeyContext

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/widget/{public_key}", tags=["widget"])

DAY_SECONDS = 86_400


async def get_widget_context(public_key: str, request: Request, db: DbSession) -> KeyContext:
    return await widget_service.authenticate(db, public_key, request.headers.get("origin"))


WidgetContext = Annotated[KeyContext, Depends(get_widget_context)]


async def _limit(bucket: str, limit: int, detail: str, window_seconds: int = 60) -> None:
    retry_after = await rate_limit.hit(bucket, limit, window_seconds)
    if retry_after is not None:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, detail, headers={"Retry-After": str(retry_after)}
        )


@router.get("/config", response_model=WidgetConfig)
async def widget_config(ctx: WidgetContext):
    """How the widget should look. `active: false` means the widget should stay hidden."""
    return widget_service.widget_config(ctx)


@router.post("/chat", responses={200: {"content": {"text/event-stream": {}}}})
async def widget_chat(body: WidgetChatRequest, ctx: WidgetContext, request: Request, db: DbSession):
    """Send a visitor's message; the reply streams as Server-Sent Events, like `POST /chat` with stream=true."""
    bot_id = ctx.bot.id
    ip = request.client.host if request.client else "unknown"
    busy = "Too many messages. Please wait a moment and try again."
    await _limit(f"widget-ip:{bot_id}:{ip}", settings.widget_rate_limit_per_minute_per_ip, busy)
    await _limit(
        f"widget-visitor:{bot_id}:{body.visitor_id}", settings.widget_rate_limit_per_minute_per_visitor, busy
    )
    daily = BotConfig.model_validate(ctx.bot.config).embed.daily_message_limit
    await _limit(
        f"widget-day:{bot_id}",
        daily,
        "This chat has reached its limit for today. Please try again tomorrow.",
        window_seconds=DAY_SECONDS,
    )

    try:
        turn = await chat_service.prepare_turn(
            db, ctx, body.message, body.conversation_id, visitor_id=body.visitor_id
        )
    except (chat_service.BotUnavailableError, ConflictError) as e:
        # e.g. "account suspended" or "no Anthropic API key": for the admin, not anonymous visitors.
        logger.warning("Widget chat unavailable for bot %s: %s", bot_id, e.detail)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Chat is unavailable right now.") from e
    return StreamingResponse(
        chat_service.stream_reply(turn, public=True),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageRead])
async def widget_messages(
    conversation_id: uuid.UUID,
    ctx: WidgetContext,
    db: DbSession,
    visitor_id: Annotated[VisitorId, Header(alias="X-Visitor-Id")],
):
    """The visitor's own conversation (latest 50 messages, oldest first), to restore the chat after a reload."""
    conversation = await db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.bot_id == ctx.bot.id,
            Conversation.channel == ConversationChannel.WIDGET,
            Conversation.visitor_id == visitor_id,
        )
    )
    if conversation is None:
        raise NotFoundError("Conversation not found")
    rows = await db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(50)
    )
    return list(rows)[::-1]
