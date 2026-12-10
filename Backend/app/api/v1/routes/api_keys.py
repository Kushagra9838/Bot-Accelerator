import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import DbSession, TenantAccess, require_tenant_access
from app.schemas.chat import ApiKeyCreate, ApiKeyCreated, ApiKeyRead
from app.services import api_keys as key_service

router = APIRouter(
    prefix="/admin/tenants/{tenant_id}/bots/{bot_id}/api-keys",
    tags=["admin-api-keys"],
    dependencies=[Depends(require_tenant_access)],
)


@router.get("", response_model=list[ApiKeyRead])
async def list_keys(tenant_id: uuid.UUID, bot_id: uuid.UUID, db: DbSession):
    return await key_service.list_keys(db, tenant_id, bot_id)


@router.post("", response_model=ApiKeyCreated, status_code=status.HTTP_201_CREATED)
async def create_key(
    tenant_id: uuid.UUID, bot_id: uuid.UUID, body: ApiKeyCreate, by: TenantAccess, db: DbSession
):
    """Creates a secret key for the chat API. The key is returned once and can't be retrieved later."""
    key, raw = await key_service.create_key(db, tenant_id, bot_id, body.name, by)
    return ApiKeyCreated(**ApiKeyRead.model_validate(key).model_dump(), key=raw)


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_key(tenant_id: uuid.UUID, bot_id: uuid.UUID, key_id: uuid.UUID, db: DbSession):
    """Revokes the key immediately. Clients using it get 401."""
    await key_service.revoke_key(db, tenant_id, bot_id, key_id)
