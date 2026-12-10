import uuid

import pytest

from app.core.config import settings

pytestmark = pytest.mark.anyio

TENANTS = f"{settings.api_v1_prefix}/admin/tenants"


@pytest.fixture
async def tenant(client, auth_headers, tenant_login):
    r = await client.post(TENANTS, json={"name": f"Bot Tenant {uuid.uuid4().hex[:6]}"}, headers=auth_headers)
    tenant = r.json()
    # Active bots need a provider key; give this tenant keys for every provider.
    for provider in ("anthropic", "openai", "google", "xai"):
        await client.put(
            f"{TENANTS}/{tenant['id']}/provider-keys/{provider}",
            json={"api_key": f"test-key-{provider}-0000"},
            headers=await tenant_login(tenant["id"]),
        )
    return tenant


def bots_url(tenant_id):
    return f"{TENANTS}/{tenant_id}/bots"


async def test_create_bot_with_default_config(client, auth_headers, tenant):
    r = await client.post(bots_url(tenant["id"]), json={"name": "Support"}, headers=auth_headers)
    assert r.status_code == 201
    bot = r.json()
    assert bot["public_key"].startswith("pk_")
    assert bot["config"]["model"]["provider"] == "anthropic"
    assert bot["config"]["widget"]["position"] == "bottom-right"
    assert bot["config"]["embed"]["allowed_domains"] == []
    assert bot["config"]["rag"]["enabled"] is False


async def test_google_provider_accepted(client, auth_headers, tenant):
    config = {"model": {"provider": "google", "model": "gemini-4-hydrogen"}}
    r = await client.post(
        bots_url(tenant["id"]), json={"name": "Gem", "config": config}, headers=auth_headers
    )
    assert r.status_code == 201
    assert r.json()["config"]["model"]["provider"] == "google"


async def test_xai_grok_provider_accepted(client, auth_headers, tenant):
    config = {"model": {"provider": "xai", "model": "grok-4.7"}}
    r = await client.post(
        bots_url(tenant["id"]), json={"name": "Grok", "config": config}, headers=auth_headers
    )
    assert r.status_code == 201 and r.json()["config"]["model"]["provider"] == "xai"


async def test_xai_is_not_an_embedding_provider(client, auth_headers, tenant):
    r = await client.post(
        bots_url(tenant["id"]),
        json={"name": "X", "config": {"rag": {"embedding_provider": "xai"}}},
        headers=auth_headers,
    )
    assert r.status_code == 422


async def test_create_bot_with_full_config(client, auth_headers, tenant):
    config = {
        "model": {"provider": "openai", "model": "gpt-x", "system_prompt": "Be brief.", "temperature": 0.2},
        "widget": {
            "display_name": "Ava",
            "primary_color": "#FF0000",
            "avatar_url": "https://cdn.example.com/a.png",
        },
        "embed": {"allowed_domains": ["Example.com", "*.example.com", "localhost:3000", "example.com"]},
        "rag": {"enabled": True, "top_k": 8, "min_similarity": 0.75},
    }
    r = await client.post(
        bots_url(tenant["id"]), json={"name": "Sales", "config": config}, headers=auth_headers
    )
    assert r.status_code == 201
    cfg = r.json()["config"]
    assert cfg["model"]["max_tokens"] == 1024  # default kept
    assert cfg["embed"]["allowed_domains"] == ["example.com", "*.example.com", "localhost:3000"]
    assert cfg["rag"]["top_k"] == 8


@pytest.mark.parametrize(
    "config",
    [
        {"model": {"temperature": 1.5}},
        {"model": {"provider": "unknown"}},
        {"widget": {"primary_color": "red"}},
        {"widget": {"position": "top"}},
        {"embed": {"allowed_domains": ["https://example.com/path"]}},
        {"rag": {"top_k": 0}},
    ],
)
async def test_invalid_config_rejected(client, auth_headers, tenant, config):
    r = await client.post(
        bots_url(tenant["id"]), json={"name": "Bad", "config": config}, headers=auth_headers
    )
    assert r.status_code == 422


async def test_patch_merges_config(client, auth_headers, tenant):
    bot = (
        await client.post(
            bots_url(tenant["id"]),
            json={
                "name": "B",
                "config": {"model": {"system_prompt": "Keep me"}, "widget": {"display_name": "Ava"}},
            },
            headers=auth_headers,
        )
    ).json()
    url = f"{bots_url(tenant['id'])}/{bot['id']}"

    r = await client.patch(
        url,
        json={
            "status": "inactive",
            "config": {"model": {"temperature": 0.1}, "widget": {"display_name": None}},
        },
        headers=auth_headers,
    )
    assert r.status_code == 200
    cfg = r.json()["config"]
    assert r.json()["status"] == "inactive"
    assert cfg["model"]["temperature"] == 0.1
    assert cfg["model"]["system_prompt"] == "Keep me"  # untouched field preserved
    assert cfg["widget"]["display_name"] is None  # nullable field can be cleared

    # Non-nullable config fields reject explicit null.
    r = await client.patch(url, json={"config": {"model": {"temperature": None}}}, headers=auth_headers)
    assert r.status_code == 422


async def test_rotate_key(client, auth_headers, tenant):
    bot = (await client.post(bots_url(tenant["id"]), json={"name": "K"}, headers=auth_headers)).json()
    r = await client.post(f"{bots_url(tenant['id'])}/{bot['id']}/rotate-key", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["public_key"] != bot["public_key"]


async def test_list_and_delete_bot(client, auth_headers, tenant):
    url = bots_url(tenant["id"])
    a = (await client.post(url, json={"name": "Alpha"}, headers=auth_headers)).json()
    await client.post(url, json={"name": "Beta"}, headers=auth_headers)

    r = await client.get(url, params={"search": "alp"}, headers=auth_headers)
    assert r.json()["total"] == 1

    assert (await client.delete(f"{url}/{a['id']}", headers=auth_headers)).status_code == 204
    assert (await client.get(f"{url}/{a['id']}", headers=auth_headers)).status_code == 404
    assert (await client.get(url, headers=auth_headers)).json()["total"] == 1


async def test_bot_scoped_to_tenant(client, auth_headers, tenant):
    other = (
        await client.post(TENANTS, json={"name": f"Other {uuid.uuid4().hex[:6]}"}, headers=auth_headers)
    ).json()
    bot = (await client.post(bots_url(tenant["id"]), json={"name": "Mine"}, headers=auth_headers)).json()
    r = await client.get(f"{bots_url(other['id'])}/{bot['id']}", headers=auth_headers)
    assert r.status_code == 404


async def test_deleting_tenant_soft_deletes_bots(client, auth_headers, tenant):
    bot = (await client.post(bots_url(tenant["id"]), json={"name": "Gone"}, headers=auth_headers)).json()
    assert (await client.delete(f"{TENANTS}/{tenant['id']}", headers=auth_headers)).status_code == 204
    assert (
        await client.get(f"{bots_url(tenant['id'])}/{bot['id']}", headers=auth_headers)
    ).status_code == 404
    assert (
        await client.post(bots_url(tenant["id"]), json={"name": "X"}, headers=auth_headers)
    ).status_code == 404
