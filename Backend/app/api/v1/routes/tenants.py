import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import DbSession, get_current_admin, require_tenant_access
from app.models import TenantStatus
from app.schemas.common import Page, PageParams
from app.schemas.tenant import TenantCreate, TenantRead, TenantUpdate
from app.services import tenants as tenant_service

router = APIRouter(prefix="/admin/tenants", tags=["admin-tenants"])
admin_only = [Depends(get_current_admin)]


@router.post("", response_model=TenantRead, status_code=status.HTTP_201_CREATED, dependencies=admin_only)
async def create_tenant(body: TenantCreate, db: DbSession):
    return await tenant_service.create_tenant(db, body)


@router.get("", response_model=Page[TenantRead], dependencies=admin_only)
async def list_tenants(
    db: DbSession,
    page: Annotated[PageParams, Depends()],
    search: Annotated[str | None, Query(max_length=100)] = None,
    status: TenantStatus | None = None,
):
    items, total = await tenant_service.list_tenants(
        db, search=search, status=status, limit=page.limit, offset=page.offset
    )
    return Page(items=items, total=total, limit=page.limit, offset=page.offset)


@router.get("/{tenant_id}", response_model=TenantRead, dependencies=[Depends(require_tenant_access)])
async def get_tenant(tenant_id: uuid.UUID, db: DbSession):
    return await tenant_service.get_tenant(db, tenant_id)


@router.patch("/{tenant_id}", response_model=TenantRead, dependencies=admin_only)
async def update_tenant(tenant_id: uuid.UUID, body: TenantUpdate, db: DbSession):
    return await tenant_service.update_tenant(db, tenant_id, body)


@router.delete("/{tenant_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=admin_only)
async def delete_tenant(tenant_id: uuid.UUID, db: DbSession):
    """Soft-deletes the tenant and all its bots."""
    await tenant_service.delete_tenant(db, tenant_id)
