"""A tenant's team (users and invites), activity log and usage stats."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import DbSession, TenantAccess, TenantManager
from app.schemas.stats import PlatformStats
from app.schemas.team import (
    ActivityRead,
    InviteCreate,
    InviteCreated,
    InviteRead,
    TenantUserRead,
    TenantUserUpdate,
)
from app.services import audit
from app.services import stats as stats_service
from app.services import team as team_service

router = APIRouter(prefix="/admin/tenants/{tenant_id}", tags=["tenant-team"])


@router.get("/users", response_model=list[TenantUserRead])
async def list_users(tenant_id: uuid.UUID, _: TenantAccess, db: DbSession):
    return await team_service.list_users(db, tenant_id)


@router.patch("/users/{user_id}", response_model=TenantUserRead)
async def update_user(
    tenant_id: uuid.UUID, user_id: uuid.UUID, body: TenantUserUpdate, _: TenantManager, db: DbSession
):
    """Change someone's role or deactivate them (which signs them out). A tenant always keeps one owner."""
    return await team_service.update_user(db, tenant_id, user_id, body.role, body.is_active)


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_user(tenant_id: uuid.UUID, user_id: uuid.UUID, _: TenantManager, db: DbSession):
    await team_service.remove_user(db, tenant_id, user_id)


@router.get("/invites", response_model=list[InviteRead])
async def list_invites(tenant_id: uuid.UUID, _: TenantManager, db: DbSession):
    """Invites that haven't been accepted or revoked (expired ones included, so they can be re-sent)."""
    return await team_service.list_open_invites(db, tenant_id)


@router.post("/invites", response_model=InviteCreated, status_code=status.HTTP_201_CREATED)
async def create_invite(tenant_id: uuid.UUID, body: InviteCreate, by: TenantManager, db: DbSession):
    """Creates a one-time invite link. The token is returned only here; re-inviting replaces the old link."""
    invite, token = await team_service.create_invite(db, tenant_id, body.email, body.role, by)
    return InviteCreated(**InviteRead.model_validate(invite).model_dump(), token=token)


@router.delete("/invites/{invite_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_invite(tenant_id: uuid.UUID, invite_id: uuid.UUID, _: TenantManager, db: DbSession):
    await team_service.revoke_invite(db, tenant_id, invite_id)


@router.get("/activity", response_model=list[ActivityRead])
async def activity(
    tenant_id: uuid.UUID, _: TenantAccess, db: DbSession, limit: Annotated[int, Query(ge=1, le=200)] = 50
):
    """Recent changes in this tenant and who made them, newest first."""
    return await audit.list_events(db, tenant_id, limit)


@router.get("/stats", response_model=PlatformStats)
async def tenant_stats(
    tenant_id: uuid.UUID, _: TenantAccess, db: DbSession, days: Annotated[int, Query(ge=1, le=90)] = 14
):
    """The same numbers as the platform dashboard, for this tenant only."""
    return await stats_service.platform_stats(db, days=days, tenant_id=tenant_id)
