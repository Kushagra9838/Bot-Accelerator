import asyncio

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Admin
from tests.conftest import TEST_PASSWORD

pytestmark = pytest.mark.anyio

LOGIN = f"{settings.api_v1_prefix}/admin/auth/login"
CHANGE_PASSWORD = f"{settings.api_v1_prefix}/admin/auth/change-password"


async def login(client, email, password):
    return await client.post(LOGIN, json={"email": email, "password": password})


async def change_password(client, token, current, new):
    return await client.post(
        CHANGE_PASSWORD,
        json={"current_password": current, "new_password": new},
        headers={"Authorization": f"Bearer {token}"},
    )


async def test_default_admin_is_seeded():
    async with SessionLocal() as db:
        seeded = await db.scalar(select(Admin).where(Admin.email == settings.admin_email.lower()))
    assert seeded is not None


async def test_login_success_is_case_insensitive(client, admin):
    r = await login(client, admin.email.upper(), TEST_PASSWORD)
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == settings.access_token_expire_minutes * 60


@pytest.mark.parametrize("email_suffix,password", [("", "wrong-password"), ("x", TEST_PASSWORD)])
async def test_login_rejects_bad_credentials(client, admin, email_suffix, password):
    r = await login(client, admin.email + email_suffix, password)
    assert r.status_code == 401
    assert r.json()["detail"] == "Invalid email or password"


async def test_login_rejects_inactive_admin(client, admin):
    async with SessionLocal() as db:
        (await db.get(Admin, admin.id)).is_active = False
        await db.commit()
    r = await login(client, admin.email, TEST_PASSWORD)
    assert r.status_code == 401


async def test_me_returns_current_admin(client, admin):
    token = (await login(client, admin.email, TEST_PASSWORD)).json()["access_token"]
    r = await client.get(
        f"{settings.api_v1_prefix}/admin/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert r.status_code == 200
    assert r.json()["email"] == admin.email and "password_hash" not in r.json()
    assert (await client.get(f"{settings.api_v1_prefix}/admin/auth/me")).status_code == 401


LOGOUT = f"{settings.api_v1_prefix}/admin/auth/logout"
ME = f"{settings.api_v1_prefix}/admin/auth/me"


async def test_logout_revokes_only_that_token(client, admin):
    token_a = (await login(client, admin.email, TEST_PASSWORD)).json()["access_token"]
    token_b = (await login(client, admin.email, TEST_PASSWORD)).json()["access_token"]
    assert token_a != token_b

    r = await client.post(LOGOUT, headers={"Authorization": f"Bearer {token_a}"})
    assert r.status_code == 204

    assert (await client.get(ME, headers={"Authorization": f"Bearer {token_a}"})).status_code == 401
    assert (await client.post(LOGOUT, headers={"Authorization": f"Bearer {token_a}"})).status_code == 401
    # The other session is unaffected.
    assert (await client.get(ME, headers={"Authorization": f"Bearer {token_b}"})).status_code == 200


async def test_logout_requires_token(client):
    assert (await client.post(LOGOUT)).status_code == 401


async def test_change_password_requires_token(client):
    r = await client.post(CHANGE_PASSWORD, json={"current_password": "a", "new_password": "newpass123"})
    assert r.status_code == 401


async def test_change_password_rejects_garbage_token(client):
    r = await change_password(client, "not-a-jwt", "a", "newpass123")
    assert r.status_code == 401


async def test_change_password_flow(client, admin):
    token = (await login(client, admin.email, TEST_PASSWORD)).json()["access_token"]

    assert (await change_password(client, token, "wrong", "newpass123")).status_code == 400
    assert (await change_password(client, token, TEST_PASSWORD, "short")).status_code == 422
    assert (await change_password(client, token, TEST_PASSWORD, TEST_PASSWORD)).status_code == 400

    # Token iat has 1s resolution; make sure the change lands in a later second.
    await asyncio.sleep(1.1)
    r = await change_password(client, token, TEST_PASSWORD, "newpass123")
    assert r.status_code == 200
    new_token = r.json()["access_token"]

    # Old token is revoked, old password fails, new token and password work.
    assert (await change_password(client, token, "newpass123", "another123")).status_code == 401
    assert (await login(client, admin.email, TEST_PASSWORD)).status_code == 401
    assert (await login(client, admin.email, "newpass123")).status_code == 200
    assert (await change_password(client, new_token, "newpass123", "another123")).status_code == 200
