import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import DbSession, TenantAccess, require_tenant_access
from app.schemas.tool import (
    ToolCallRead,
    ToolCreate,
    ToolRead,
    ToolTestRequest,
    ToolTestResult,
    ToolUpdate,
    ToolWithSecret,
)
from app.services import tools as tool_service

router = APIRouter(
    prefix="/admin/tenants/{tenant_id}/bots/{bot_id}/tools",
    tags=["admin-tools"],
    dependencies=[Depends(require_tenant_access)],
)


def _with_secret(tool, secret: str) -> ToolWithSecret:
    return ToolWithSecret(**ToolRead.model_validate(tool).model_dump(), signing_secret=secret)


@router.get("", response_model=list[ToolRead])
async def list_tools(tenant_id: uuid.UUID, bot_id: uuid.UUID, db: DbSession):
    return await tool_service.list_tools(db, tenant_id, bot_id)


@router.post("", response_model=ToolWithSecret, status_code=status.HTTP_201_CREATED)
async def create_tool(
    tenant_id: uuid.UUID, bot_id: uuid.UUID, body: ToolCreate, by: TenantAccess, db: DbSession
):
    """Registers an endpoint on the client's backend. The signing secret is returned once."""
    tool, secret = await tool_service.create_tool(db, tenant_id, bot_id, body, by)
    return _with_secret(tool, secret)


@router.get("/calls", response_model=list[ToolCallRead])
async def list_calls(
    tenant_id: uuid.UUID,
    bot_id: uuid.UUID,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
):
    """Recent tool calls made by this bot, newest first. Response bodies are never stored."""
    return await tool_service.list_calls(db, tenant_id, bot_id, limit)


@router.get("/{tool_id}", response_model=ToolRead)
async def get_tool(tenant_id: uuid.UUID, bot_id: uuid.UUID, tool_id: uuid.UUID, db: DbSession):
    return await tool_service.get_tool(db, tenant_id, bot_id, tool_id)


@router.patch("/{tool_id}", response_model=ToolRead)
async def update_tool(
    tenant_id: uuid.UUID, bot_id: uuid.UUID, tool_id: uuid.UUID, body: ToolUpdate, db: DbSession
):
    return await tool_service.update_tool(db, tenant_id, bot_id, tool_id, body)


@router.post("/{tool_id}/rotate-secret", response_model=ToolWithSecret)
async def rotate_secret(tenant_id: uuid.UUID, bot_id: uuid.UUID, tool_id: uuid.UUID, db: DbSession):
    """Issues a new signing secret, used immediately. Update the client's server right away."""
    tool, secret = await tool_service.rotate_secret(db, tenant_id, bot_id, tool_id)
    return _with_secret(tool, secret)


@router.post("/{tool_id}/test", response_model=ToolTestResult)
async def test_tool(
    tenant_id: uuid.UUID, bot_id: uuid.UUID, tool_id: uuid.UUID, body: ToolTestRequest, db: DbSession
):
    """Calls the endpoint with sample arguments (context.test = true) and shows what the model would see."""
    outcome = await tool_service.try_tool(db, tenant_id, bot_id, tool_id, body.arguments, body.user_id)
    return ToolTestResult(
        status=outcome.status,
        http_status=outcome.http_status,
        latency_ms=outcome.latency_ms,
        is_error=outcome.is_error,
        content=outcome.content,
        error=outcome.error,
    )


@router.delete("/{tool_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tool(tenant_id: uuid.UUID, bot_id: uuid.UUID, tool_id: uuid.UUID, db: DbSession):
    await tool_service.delete_tool(db, tenant_id, bot_id, tool_id)
