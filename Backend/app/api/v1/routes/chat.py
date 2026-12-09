"""Public chat API for clients' backends. Authenticated with a bot's secret API key."""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.api.deps import ClientKey, DbSession
from app.core.config import settings
from app.core.exceptions import NotFoundError
from app.models import Conversation, Message, TenantStatus
from app.schemas.bot import BotConfig
from app.schemas.chat import ChatRequest, ChatResponse, MessageRead, Usage, WidgetConfig
from app.services import chat as chat_service
from app.services import rate_limit

router = APIRouter(prefix="/chat", tags=["chat"])


async def _enforce_rate_limit(ctx) -> None:
    retry_after = await rate_limit.hit(f"chat:{ctx.key.id}", settings.chat_rate_limit_per_minute)
    if retry_after is not None:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Rate limit exceeded for this API key",
            headers={"Retry-After": str(retry_after)},
        )


@router.post(
    "",
    response_model=ChatResponse,
    responses={200: {"content": {"text/event-stream": {}}, "description": "JSON, or SSE when stream=true"}},
)
async def chat(body: ChatRequest, ctx: ClientKey, db: DbSession):
    """Send a user message and get the bot's reply.

    - `stream: false` returns one JSON object.
    - `stream: true` returns Server-Sent Events: `start` (conversation_id), `sources`, `delta` (text chunks),
      `tool_call` / `tool_result` (name, ok) while the bot looks something up, then `done`
      (message_id, finish_reason, usage) or `error`.

    Pass the returned `conversation_id` (and the same `user_id`) with follow-up messages to continue
    the conversation.
    """
    await _enforce_rate_limit(ctx)
    turn = await chat_service.prepare_turn(db, ctx, body.message, body.conversation_id, body.user_id)
    if body.stream:
        return StreamingResponse(
            chat_service.stream_reply(turn),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    message, result = await chat_service.reply(turn)
    return ChatResponse(
        conversation_id=turn.conversation.id,
        message_id=message.id,
        answer=message.content,
        sources=turn.sources,
        finish_reason=result.finish_reason,
        usage=Usage(input_tokens=result.input_tokens, output_tokens=result.output_tokens),
    )


@router.get("/config", response_model=WidgetConfig)
async def widget_config(ctx: ClientKey):
    """The bot's widget appearance from the admin console, so client apps can match it."""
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


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageRead])
async def conversation_messages(
    conversation_id: uuid.UUID,
    ctx: ClientKey,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
):
    """A conversation's messages, oldest first (the latest `limit`)."""
    conversation = await db.scalar(
        select(Conversation).where(Conversation.id == conversation_id, Conversation.bot_id == ctx.bot.id)
    )
    if conversation is None:
        raise NotFoundError("Conversation not found")
    rows = await db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(limit)
    )
    return list(rows)[::-1]
