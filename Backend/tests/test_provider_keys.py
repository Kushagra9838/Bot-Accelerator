import uuid

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import TenantProviderKey
from app.services.provider_keys import get_decrypted_key

pytestmark = pytest.mark.anyio

TENANTS = f"{settings.api_v1_prefix}/admin/tenants"
SECRET = "sk-test-SUPERSECRET-1234567890-abcd"


@pytest.fixture
async def tenant(client, auth_headers):
    r = await client.post(TENANTS, json={"name": f"Keys {uuid.uuid4().hex[:6]}"}, headers=auth_headers)
    return r.json()


@pytest.fixture
async def owner(tenant, tenant_login):
    return await tenant_login(tenant["id"])


def keys_url(tenant_id, provider=""):
    return f"{TENANTS}/{tenant_id}/provider-keys" + (f"/{provider}" if provider else "")


async def test_set_list_and_never_return_key(client, auth_headers, tenant, owner):
    r = await client.get(keys_url(tenant["id"]), headers=auth_headers)
    assert [k["configured"] for k in r.json()] == [False, False, False, False]

    r = await client.put(keys_url(tenant["id"], "openai"), json={"api_key": f"  {SECRET}\n"}, headers=owner)
    assert r.status_code == 200
    body = r.json()
    assert (body["provider"], body["configured"], body["key_hint"]) == ("openai", True, "abcd")
    assert SECRET not in r.text

    r = await client.get(keys_url(tenant["id"]), headers=auth_headers)
    assert SECRET not in r.text
    assert {k["provider"]: k["configured"] for k in r.json()} == {
        "anthropic": False,
        "openai": True,
        "google": False,
        "xai": False,
    }


async def test_key_is_encrypted_at_rest(client, auth_headers, tenant, owner):
    await client.put(keys_url(tenant["id"], "anthropic"), json={"api_key": SECRET}, headers=owner)
    tenant_id = uuid.UUID(tenant["id"])
    async with SessionLocal() as db:
        row = await db.scalar(select(TenantProviderKey).where(TenantProviderKey.tenant_id == tenant_id))
        assert SECRET not in row.ciphertext and "SUPERSECRET" not in row.ciphertext
        assert row.updated_by_user_id is not None and row.updated_by_admin_id is None
        assert await get_decrypted_key(db, tenant_id, "anthropic") == SECRET


async def test_validation_error_does_not_echo_key(client, auth_headers, tenant, owner):
    r = await client.put(
        keys_url(tenant["id"], "openai"), json={"api_key": "sk bad key with spaces"}, headers=owner
    )
    assert r.status_code == 422
    assert "bad key" not in r.text


async def test_unknown_provider_rejected(client, auth_headers, tenant, owner):
    r = await client.put(keys_url(tenant["id"], "mistral"), json={"api_key": SECRET}, headers=owner)
    assert r.status_code == 422


async def test_requires_admin(client, tenant):
    assert (await client.get(keys_url(tenant["id"]))).status_code == 401
    assert (await client.put(keys_url(tenant["id"], "openai"), json={"api_key": SECRET})).status_code == 401


async def test_active_bot_requires_key(client, auth_headers, tenant, owner):
    bots = f"{TENANTS}/{tenant['id']}/bots"
    r = await client.post(bots, json={"name": "No key"}, headers=auth_headers)  # default: active, anthropic
    assert r.status_code == 409
    assert "Anthropic API key" in r.json()["detail"]

    bot = (await client.post(bots, json={"name": "Draft", "status": "inactive"}, headers=auth_headers)).json()
    r = await client.patch(f"{bots}/{bot['id']}", json={"status": "active"}, headers=auth_headers)
    assert r.status_code == 409

    await client.put(keys_url(tenant["id"], "anthropic"), json={"api_key": SECRET}, headers=owner)
    r = await client.patch(f"{bots}/{bot['id']}", json={"status": "active"}, headers=auth_headers)
    assert r.status_code == 200

    # Switching an active bot to a provider without a key is blocked too.
    r = await client.patch(
        f"{bots}/{bot['id']}", json={"config": {"model": {"provider": "google"}}}, headers=auth_headers
    )
    assert r.status_code == 409


async def test_removing_key_deactivates_bots(client, auth_headers, tenant, owner):
    bots = f"{TENANTS}/{tenant['id']}/bots"
    await client.put(keys_url(tenant["id"], "openai"), json={"api_key": SECRET}, headers=owner)
    cfg = {"model": {"provider": "openai", "model": "gpt-6-luna"}}
    a = (await client.post(bots, json={"name": "A", "config": cfg}, headers=auth_headers)).json()
    await client.post(bots, json={"name": "B", "config": cfg, "status": "inactive"}, headers=auth_headers)

    r = await client.delete(keys_url(tenant["id"], "openai"), headers=owner)
    assert r.status_code == 200 and r.json() == {"deactivated_bots": 1}
    assert (await client.get(f"{bots}/{a['id']}", headers=auth_headers)).json()["status"] == "inactive"
    assert (await client.delete(keys_url(tenant["id"], "openai"), headers=owner)).status_code == 404


async def test_deleting_tenant_destroys_keys(client, auth_headers, tenant, owner):
    await client.put(keys_url(tenant["id"], "google"), json={"api_key": SECRET}, headers=owner)
    await client.delete(f"{TENANTS}/{tenant['id']}", headers=auth_headers)
    async with SessionLocal() as db:
        rows = list(
            await db.scalars(
                select(TenantProviderKey).where(TenantProviderKey.tenant_id == uuid.UUID(tenant["id"]))
            )
        )
    assert rows == []


async def test_only_owners_change_keys(client, auth_headers, tenant, tenant_login):
    member = await tenant_login(tenant["id"], role="member")
    for headers in (auth_headers, member):  # the super admin and members can't
        r = await client.put(keys_url(tenant["id"], "openai"), json={"api_key": SECRET}, headers=headers)
        assert r.status_code == 403
        assert (await client.delete(keys_url(tenant["id"], "openai"), headers=headers)).status_code == 403
    # ...but both can see which providers are configured
    assert (await client.get(keys_url(tenant["id"]), headers=auth_headers)).status_code == 200
    assert (await client.get(keys_url(tenant["id"]), headers=member)).status_code == 200


async def test_other_tenants_cannot_see_keys(client, auth_headers, tenant, tenant_login):
    other = (
        await client.post(TENANTS, json={"name": f"Other {uuid.uuid4().hex[:6]}"}, headers=auth_headers)
    ).json()
    stranger = await tenant_login(other["id"])
    assert (await client.get(keys_url(tenant["id"]), headers=stranger)).status_code == 404
    r = await client.put(keys_url(tenant["id"], "openai"), json={"api_key": SECRET}, headers=stranger)
    assert r.status_code == 404
