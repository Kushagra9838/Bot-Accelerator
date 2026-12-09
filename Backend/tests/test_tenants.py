import uuid

import pytest

from app.core.config import settings

pytestmark = pytest.mark.anyio

TENANTS = f"{settings.api_v1_prefix}/admin/tenants"


def unique(prefix="acme"):
    return f"{prefix}-{uuid.uuid4().hex[:6]}"


async def test_requires_admin_token(client):
    assert (await client.get(TENANTS)).status_code == 401
    assert (await client.post(TENANTS, json={"name": "x"})).status_code == 401


async def test_create_generates_slug(client, auth_headers):
    name = unique("Acme Corp")
    r = await client.post(TENANTS, json={"name": name, "contact_email": "Ops@Acme.io"}, headers=auth_headers)
    assert r.status_code == 201
    body = r.json()
    assert body["slug"] == name.lower().replace(" ", "-")
    assert body["status"] == "active"


async def test_duplicate_slug_conflicts(client, auth_headers):
    slug = unique()
    assert (
        await client.post(TENANTS, json={"name": "A", "slug": slug}, headers=auth_headers)
    ).status_code == 201
    r = await client.post(TENANTS, json={"name": "B", "slug": slug}, headers=auth_headers)
    assert r.status_code == 409


@pytest.mark.parametrize("slug", ["Has Space", "-leading", "a", "UPPER_case"])
async def test_invalid_slug_rejected(client, auth_headers, slug):
    r = await client.post(TENANTS, json={"name": "X", "slug": slug}, headers=auth_headers)
    assert r.status_code == 422


async def test_get_update_list_and_soft_delete(client, auth_headers):
    slug = unique()
    tenant = (await client.post(TENANTS, json={"name": "Old", "slug": slug}, headers=auth_headers)).json()
    url = f"{TENANTS}/{tenant['id']}"

    r = await client.patch(url, json={"name": "New", "status": "suspended"}, headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["name"] == "New" and r.json()["status"] == "suspended" and r.json()["slug"] == slug

    assert (await client.patch(url, json={"name": None}, headers=auth_headers)).status_code == 422

    r = await client.get(TENANTS, params={"search": slug, "status": "suspended"}, headers=auth_headers)
    assert r.json()["total"] == 1 and r.json()["items"][0]["id"] == tenant["id"]

    assert (await client.delete(url, headers=auth_headers)).status_code == 204
    assert (await client.get(url, headers=auth_headers)).status_code == 404
    r = await client.get(TENANTS, params={"search": slug}, headers=auth_headers)
    assert r.json()["total"] == 0

    # The slug of a deleted tenant can be reused.
    assert (
        await client.post(TENANTS, json={"name": "Again", "slug": slug}, headers=auth_headers)
    ).status_code == 201


async def test_pagination(client, auth_headers):
    tag = unique("page")
    for i in range(3):
        await client.post(TENANTS, json={"name": f"{tag} {i}"}, headers=auth_headers)
    r = await client.get(TENANTS, params={"search": tag, "limit": 2, "offset": 0}, headers=auth_headers)
    body = r.json()
    assert body["total"] == 3 and len(body["items"]) == 2
    r = await client.get(TENANTS, params={"search": tag, "limit": 2, "offset": 2}, headers=auth_headers)
    assert len(r.json()["items"]) == 1


async def test_unknown_tenant_is_404(client, auth_headers):
    assert (await client.get(f"{TENANTS}/{uuid.uuid4()}", headers=auth_headers)).status_code == 404
