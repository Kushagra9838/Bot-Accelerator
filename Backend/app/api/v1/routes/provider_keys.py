import uuid

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, TenantOwner, require_tenant_access
from app.models import Provider
from app.schemas.provider_key import ProviderKeyRemoved, ProviderKeyStatus, ProviderKeyUpdate
from app.services import provider_keys as key_service

router = APIRouter(
    prefix="/admin/tenants/{tenant_id}/provider-keys",
    tags=["admin-provider-keys"],
    dependencies=[Depends(require_tenant_access)],
)


@router.get("", response_model=list[ProviderKeyStatus])
async def list_keys(tenant_id: uuid.UUID, db: DbSession):
    """Which providers have a key. Keys themselves are never returned."""
    return await key_service.list_key_status(db, tenant_id)


@router.put("/{provider}", response_model=ProviderKeyStatus)
async def set_key(
    tenant_id: uuid.UUID, provider: Provider, body: ProviderKeyUpdate, by: TenantOwner, db: DbSession
):
    """Stores (or replaces) the tenant's key for this provider, encrypted. Tenant owners only: the
    keys are the tenant's own (and its bill), so even the platform admin can't set them."""
    return await key_service.set_key(db, tenant_id, provider, body.api_key.get_secret_value(), by)


@router.delete("/{provider}", response_model=ProviderKeyRemoved)
async def remove_key(tenant_id: uuid.UUID, provider: Provider, _: TenantOwner, db: DbSession):
    """Deletes the key. Active bots using this provider are set to inactive."""
    return ProviderKeyRemoved(deactivated_bots=await key_service.remove_key(db, tenant_id, provider))
