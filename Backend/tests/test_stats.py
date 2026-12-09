import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Conversation, Message

pytestmark = pytest.mark.anyio

V1 = settings.api_v1_prefix
STATS = f"{V1}/admin/stats"
TENANTS = f"{V1}/admin/tenants"


async def test_requires_admin_token(client):
    assert (await client.get(STATS)).status_code == 401


async def test_days_is_bounded(client, auth_headers):
    assert (await client.get(STATS, params={"days": 0}, headers=auth_headers)).status_code == 422
    assert (await client.get(STATS, params={"days": 91}, headers=auth_headers)).status_code == 422


async def test_counts_activity_and_excludes_deleted_bots(client, auth_headers):
    before = (await client.get(STATS, headers=auth_headers)).json()

    tenant = (
        await client.post(TENANTS, json={"name": f"Stats {uuid.uuid4().hex[:6]}"}, headers=auth_headers)
    ).json()
    bot = (
        await client.post(
            f"{TENANTS}/{tenant['id']}/bots",
            json={"name": "Busy", "status": "inactive"},
            headers=auth_headers,
        )
    ).json()

    now = datetime.now(UTC)
    async with SessionLocal() as db:
        conv = Conversation(tenant_id=tenant["id"], bot_id=bot["id"], message_count=5)
        db.add(conv)
        await db.flush()
        for role, age in [("user", 0), ("assistant", 0), ("user", 0), ("user", 3), ("user", 20)]:
            db.add(
                Message(
                    conversation_id=conv.id,
                    bot_id=bot["id"],
                    role=role,
                    content="hi",
                    created_at=now - timedelta(days=age),
                )
            )
        await db.commit()

    after = (await client.get(STATS, headers=auth_headers)).json()
    assert after["tenants"]["total"] == before["tenants"]["total"] + 1
    assert after["tenants"]["active"] == before["tenants"]["active"] + 1
    assert after["bots"]["total"] == before["bots"]["total"] + 1
    assert after["conversations"] == before["conversations"] + 1
    assert after["messages"] == before["messages"] + 5

    days = after["messages_by_day"]
    assert len(days) == 14 and days[-1]["date"] == now.date().isoformat()
    delta = [a["count"] - b["count"] for a, b in zip(days, before["messages_by_day"], strict=True)]
    # Only visitor messages inside the window: two today, one three days ago.
    assert delta[-1] == 2 and delta[-4] == 1 and sum(delta) == 3

    top = {t["bot_id"]: t for t in after["top_bots"]}
    if bot["id"] in top:  # other tests' bots may outrank it
        assert top[bot["id"]]["messages"] == 3 and top[bot["id"]]["tenant_name"] == tenant["name"]

    await client.delete(f"{TENANTS}/{tenant['id']}/bots/{bot['id']}", headers=auth_headers)
    gone = (await client.get(STATS, headers=auth_headers)).json()
    assert gone["bots"]["total"] == before["bots"]["total"]
    assert gone["conversations"] == before["conversations"]
    assert gone["messages_by_day"] == before["messages_by_day"]
    assert bot["id"] not in {t["bot_id"] for t in gone["top_bots"]}
