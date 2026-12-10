import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import BotApiKey, TenantInvite
from tests.conftest import TEST_PASSWORD

pytestmark = pytest.mark.anyio

V1 = settings.api_v1_prefix
TENANTS = f"{V1}/admin/tenants"
LOGIN = f"{V1}/tenant/auth/login"
ME = f"{V1}/auth/me"


def email():
    return f"user-{uuid.uuid4().hex[:8]}@example.com"


@pytest.fixture
async def tenant(client, auth_headers):
    r = await client.post(TENANTS, json={"name": f"Team {uuid.uuid4().hex[:6]}"}, headers=auth_headers)
    return r.json()


async def invite(client, headers, tenant_id, address, role="member"):
    r = await client.post(
        f"{TENANTS}/{tenant_id}/invites", json={"email": address, "role": role}, headers=headers
    )
    assert r.status_code == 201, r.text
    return r.json()


async def accept(client, token, password=TEST_PASSWORD):
    return await client.post(f"{V1}/invites/{token}/accept", json={"name": "Pat", "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


# ---------- invites & sign-in ----------


async def test_invite_accept_and_sign_in(client, auth_headers, tenant):
    address = email()
    created = await invite(client, auth_headers, tenant["id"], address.upper(), role="owner")
    assert created["token"].startswith("inv_") and created["email"] == address

    r = await client.get(f"{V1}/invites/{created['token']}")
    assert r.json() == {
        "tenant_name": tenant["name"],
        "email": address,
        "role": "owner",
        "expires_at": created["expires_at"],
    }

    r = await accept(client, created["token"])
    assert r.status_code == 200
    me = (await client.get(ME, headers=bearer(r.json()["access_token"]))).json()
    assert (me["kind"], me["email"], me["role"], me["tenant_id"], me["tenant_name"]) == (
        "tenant_user",
        address,
        "owner",
        tenant["id"],
        tenant["name"],
    )

    # The link is single-use, and the account can sign in normally.
    assert (await accept(client, created["token"])).status_code == 404
    r = await client.post(LOGIN, json={"email": address, "password": TEST_PASSWORD})
    assert r.status_code == 200
    assert (await client.post(LOGIN, json={"email": address, "password": "wrong-pass"})).status_code == 401


async def test_invite_token_is_stored_hashed(client, auth_headers, tenant):
    created = await invite(client, auth_headers, tenant["id"], email())
    async with SessionLocal() as db:
        row = await db.get(TenantInvite, uuid.UUID(created["id"]))
    assert created["token"] not in row.token_hash and len(row.token_hash) == 64
    listed = (await client.get(f"{TENANTS}/{tenant['id']}/invites", headers=auth_headers)).json()
    assert "token" not in listed[0]


async def test_expired_revoked_and_replaced_invites_stop_working(client, auth_headers, tenant):
    address = email()
    first = await invite(client, auth_headers, tenant["id"], address)
    second = await invite(client, auth_headers, tenant["id"], address)  # re-invite replaces the old link
    assert (await client.get(f"{V1}/invites/{first['token']}")).status_code == 404

    async with SessionLocal() as db:
        await db.execute(
            update(TenantInvite)
            .where(TenantInvite.id == uuid.UUID(second["id"]))
            .values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
        )
        await db.commit()
    assert (await accept(client, second["token"])).status_code == 404

    third = await invite(client, auth_headers, tenant["id"], email())
    await client.delete(f"{TENANTS}/{tenant['id']}/invites/{third['id']}", headers=auth_headers)
    assert (await accept(client, third["token"])).status_code == 404
    assert (await client.get(f"{V1}/invites/inv_made-up")).status_code == 404


async def test_existing_account_cannot_be_invited_again(client, auth_headers, tenant, tenant_login):
    await tenant_login(tenant["id"])
    owner_email = (await client.get(ME, headers=await tenant_login(tenant["id"]))).json()["email"]
    r = await client.post(
        f"{TENANTS}/{tenant['id']}/invites", json={"email": owner_email}, headers=auth_headers
    )
    assert r.status_code == 409


async def test_password_rules(client, auth_headers, tenant):
    created = await invite(client, auth_headers, tenant["id"], email())
    assert (await accept(client, created["token"], password="short")).status_code == 422


# ---------- isolation between tenants ----------


async def test_users_only_see_their_own_tenant(client, auth_headers, tenant, tenant_login):
    other = (
        await client.post(TENANTS, json={"name": f"Other {uuid.uuid4().hex[:6]}"}, headers=auth_headers)
    ).json()
    owner = await tenant_login(tenant["id"])

    assert (await client.get(f"{TENANTS}/{tenant['id']}", headers=owner)).status_code == 200
    for path in ("", "/bots", "/users", "/activity", "/stats", "/provider-keys"):
        assert (await client.get(f"{TENANTS}/{other['id']}{path}", headers=owner)).status_code == 404, path

    # Platform-level endpoints are for the super admin only.
    assert (await client.get(TENANTS, headers=owner)).status_code == 403
    assert (await client.post(TENANTS, json={"name": "Mine"}, headers=owner)).status_code == 403
    assert (
        await client.patch(f"{TENANTS}/{tenant['id']}", json={"name": "X"}, headers=owner)
    ).status_code == 403
    assert (await client.delete(f"{TENANTS}/{tenant['id']}", headers=owner)).status_code == 403
    assert (await client.get(f"{V1}/admin/stats", headers=owner)).status_code == 403


async def test_tenant_user_cannot_reach_other_tenants_bots(client, auth_headers, tenant, tenant_login):
    other = (
        await client.post(TENANTS, json={"name": f"Other {uuid.uuid4().hex[:6]}"}, headers=auth_headers)
    ).json()
    bot = (
        await client.post(
            f"{TENANTS}/{other['id']}/bots",
            json={"name": "Secret", "status": "inactive"},
            headers=auth_headers,
        )
    ).json()
    owner = await tenant_login(tenant["id"])
    url = f"{TENANTS}/{other['id']}/bots/{bot['id']}"
    assert (await client.get(url, headers=owner)).status_code == 404
    assert (await client.patch(url, json={"name": "Mine"}, headers=owner)).status_code == 404
    assert (await client.delete(url, headers=owner)).status_code == 404
    # Using their own tenant id in the URL doesn't help either.
    assert (await client.get(f"{TENANTS}/{tenant['id']}/bots/{bot['id']}", headers=owner)).status_code == 404


# ---------- roles ----------


async def test_members_manage_bots_but_not_the_team(client, tenant, tenant_login):
    member = await tenant_login(tenant["id"], role="member")
    r = await client.post(
        f"{TENANTS}/{tenant['id']}/bots", json={"name": "Helper", "status": "inactive"}, headers=member
    )
    assert r.status_code == 201
    assert (await client.get(f"{TENANTS}/{tenant['id']}/users", headers=member)).status_code == 200
    assert (await client.get(f"{TENANTS}/{tenant['id']}/invites", headers=member)).status_code == 403
    r = await client.post(f"{TENANTS}/{tenant['id']}/invites", json={"email": email()}, headers=member)
    assert r.status_code == 403


async def test_owner_manages_team_and_keeps_one_owner(client, tenant, tenant_login):
    owner = await tenant_login(tenant["id"])
    users_url = f"{TENANTS}/{tenant['id']}/users"
    me = (await client.get(ME, headers=owner)).json()

    created = await invite(client, owner, tenant["id"], email(), role="member")
    teammate = (await accept(client, created["token"])).json()["access_token"]
    teammate_id = (await client.get(ME, headers=bearer(teammate))).json()["id"]

    # The last owner can't step down, be deactivated or be removed.
    for change in ({"role": "member"}, {"is_active": False}):
        r = await client.patch(f"{users_url}/{me['id']}", json=change, headers=owner)
        assert r.status_code == 422 and "at least one active owner" in r.json()["detail"]
    assert (await client.delete(f"{users_url}/{me['id']}", headers=owner)).status_code == 422

    # Promoting someone applies immediately (no new sign-in needed)...
    r = await client.patch(f"{users_url}/{teammate_id}", json={"role": "owner"}, headers=owner)
    assert r.json()["role"] == "owner"
    assert (
        await client.get(f"{TENANTS}/{tenant['id']}/invites", headers=bearer(teammate))
    ).status_code == 200
    # ...and then the first owner may step down.
    assert (
        await client.patch(f"{users_url}/{me['id']}", json={"role": "member"}, headers=owner)
    ).status_code == 200


async def test_deactivation_signs_out_and_blocks_login(client, auth_headers, tenant):
    address = email()
    created = await invite(client, auth_headers, tenant["id"], address)
    token = (await accept(client, created["token"])).json()["access_token"]
    user_id = (await client.get(ME, headers=bearer(token))).json()["id"]

    await client.patch(
        f"{TENANTS}/{tenant['id']}/users/{user_id}", json={"is_active": False}, headers=auth_headers
    )
    assert (await client.get(ME, headers=bearer(token))).status_code == 401
    assert (await client.post(LOGIN, json={"email": address, "password": TEST_PASSWORD})).status_code == 401


async def test_suspended_tenant_cannot_sign_in(client, auth_headers, tenant):
    address = email()
    created = await invite(client, auth_headers, tenant["id"], address)
    token = (await accept(client, created["token"])).json()["access_token"]

    await client.patch(f"{TENANTS}/{tenant['id']}", json={"status": "suspended"}, headers=auth_headers)
    r = await client.get(ME, headers=bearer(token))
    assert r.status_code == 403 and "suspended" in r.json()["detail"]
    r = await client.post(LOGIN, json={"email": address, "password": TEST_PASSWORD})
    assert r.status_code == 403
    # Wrong password still says only "invalid", so suspension doesn't reveal the account exists.
    assert (await client.post(LOGIN, json={"email": address, "password": "wrong-pass"})).status_code == 401


async def test_password_change_and_logout(client, tenant, tenant_login):
    owner = await tenant_login(tenant["id"])
    r = await client.post(
        f"{V1}/auth/change-password",
        json={"current_password": TEST_PASSWORD, "new_password": "a-brand-new-password"},
        headers=owner,
    )
    fresh = bearer(r.json()["access_token"])
    assert (await client.get(ME, headers=owner)).status_code == 401  # older tokens stop working
    assert (await client.get(ME, headers=fresh)).status_code == 200
    assert (await client.post(f"{V1}/auth/logout", headers=fresh)).status_code == 204
    assert (await client.get(ME, headers=fresh)).status_code == 401


async def test_admin_tokens_still_work_for_admin_routes(client, auth_headers):
    me = (await client.get(ME, headers=auth_headers)).json()
    assert me["kind"] == "admin" and me["tenant_id"] is None
    assert (await client.get(f"{V1}/admin/auth/me", headers=auth_headers)).status_code == 200


# ---------- activity & attribution ----------


async def test_activity_records_who_changed_what(client, auth_headers, tenant, tenant_login):
    owner = await tenant_login(tenant["id"])
    owner_email = (await client.get(ME, headers=owner)).json()["email"]
    bots = f"{TENANTS}/{tenant['id']}/bots"

    bot = (await client.post(bots, json={"name": "Helper", "status": "inactive"}, headers=owner)).json()
    await client.patch(f"{bots}/{bot['id']}", json={"name": "Helper 2"}, headers=auth_headers)
    await client.get(f"{bots}/{bot['id']}", headers=owner)  # reads aren't recorded
    assert (
        await client.post(bots, json={"name": "Active"}, headers=owner)
    ).status_code == 409  # nor failures

    events = (await client.get(f"{TENANTS}/{tenant['id']}/activity", headers=owner)).json()
    recent = [(e["action"], e["actor_type"], e["target"]) for e in events[:2]]
    assert recent == [
        ("bot.update", "admin", {"bot_id": bot["id"]}),
        ("bot.create", "tenant_user", {}),
    ]
    assert events[1]["actor_email"] == owner_email
    assert all(e["action"] != "bot.create" or e["actor_type"] == "tenant_user" for e in events)


async def test_creator_is_recorded_on_api_keys(client, tenant, tenant_login):
    owner = await tenant_login(tenant["id"])
    bot = (
        await client.post(
            f"{TENANTS}/{tenant['id']}/bots", json={"name": "Helper", "status": "inactive"}, headers=owner
        )
    ).json()
    key = (
        await client.post(
            f"{TENANTS}/{tenant['id']}/bots/{bot['id']}/api-keys", json={"name": "Site"}, headers=owner
        )
    ).json()
    async with SessionLocal() as db:
        row = await db.scalar(select(BotApiKey).where(BotApiKey.id == uuid.UUID(key["id"])))
    assert row.created_by_user_id is not None and row.created_by_admin_id is None


async def test_tenant_stats_cover_only_that_tenant(client, tenant, tenant_login):
    owner = await tenant_login(tenant["id"])
    await client.post(
        f"{TENANTS}/{tenant['id']}/bots", json={"name": "A", "status": "inactive"}, headers=owner
    )
    stats = (await client.get(f"{TENANTS}/{tenant['id']}/stats", headers=owner)).json()
    assert stats["tenants"]["total"] == 1 and stats["bots"]["total"] == 1


# ---------- rate limits ----------


async def test_login_is_rate_limited_per_email_and_ip(monkeypatch):
    from httpx import ASGITransport, AsyncClient

    from app.main import app

    monkeypatch.setattr(settings, "login_attempts_per_minute", 2)
    monkeypatch.setattr(settings, "login_attempts_per_minute_per_ip", 3)
    octets = uuid.uuid4().bytes
    transport = ASGITransport(
        app=app, client=(f"10.{octets[0]}.{octets[1]}.{octets[2]}", 1234)
    )  # own IP bucket
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        address = email()
        for _ in range(2):
            assert (await c.post(LOGIN, json={"email": address, "password": "nope-nope"})).status_code == 401
        r = await c.post(LOGIN, json={"email": address, "password": "nope-nope"})
        assert r.status_code == 429 and "Retry-After" in r.headers  # this email
        r = await c.post(LOGIN, json={"email": email(), "password": "nope-nope"})
        assert r.status_code == 429  # this IP, even with another email
