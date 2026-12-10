import os

# Point the app at a separate test database before anything imports settings.
os.environ["POSTGRES_DB"] = "bot_test"
os.environ["REDIS_URL"] = "redis://localhost:6380/1"
os.environ.update(
    S3_BUCKET="bot-test",
    S3_ENDPOINT_URL="http://localhost:9000",
    AWS_ACCESS_KEY_ID="local-dev-access-key",
    AWS_SECRET_ACCESS_KEY="local-dev-secret-key-change-me",
    S3_SERVER_SIDE_ENCRYPTION="",
)
os.environ["TOOLS_ALLOW_PRIVATE_URLS"] = "false"  # a local .env may enable it for demos; tests check the blocks
# Every test signs in, all from one address: don't let the sign-in rate limits get in the way.
os.environ.update(
    LOGIN_ATTEMPTS_PER_MINUTE="100000",
    LOGIN_ATTEMPTS_PER_MINUTE_PER_IP="100000",
    INVITE_ATTEMPTS_PER_MINUTE="100000",
)
os.environ["ENCRYPTION_KEYS"] = "test:" + __import__("base64").urlsafe_b64encode(b"0" * 32).decode()

import uuid  # noqa: E402

import asyncpg  # noqa: E402
import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.api.deps import get_queue  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.core.storage import get_storage  # noqa: E402
from app.db.prestart import prepare_database  # noqa: E402
from app.db.redis import redis_client  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Admin  # noqa: E402

TEST_PASSWORD = "test-password-123"


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="session", autouse=True)
async def database():
    conn = await asyncpg.connect(
        user=settings.postgres_user,
        password=settings.postgres_password,
        host=settings.postgres_host,
        port=settings.postgres_port,
        database="postgres",
    )
    await conn.execute(f'DROP DATABASE IF EXISTS "{settings.postgres_db}" WITH (FORCE)')
    await conn.execute(f'CREATE DATABASE "{settings.postgres_db}"')
    await conn.close()
    await prepare_database()
    await get_storage().ensure_bucket()
    yield
    await engine.dispose()
    await redis_client.aclose()


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
async def auth_headers(client, admin):
    r = await client.post(
        f"{settings.api_v1_prefix}/admin/auth/login", json={"email": admin.email, "password": TEST_PASSWORD}
    )
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def tenant_login(client, auth_headers):
    """Signs in a user of a tenant, created through a real invite: `await tenant_login(tenant_id)` returns
    an owner's auth headers (cached per tenant and role); pass role="member" for a member."""
    cache: dict[tuple[str, str], dict[str, str]] = {}

    async def login(tenant_id: str, role: str = "owner") -> dict[str, str]:
        if (tenant_id, role) not in cache:
            v1 = settings.api_v1_prefix
            r = await client.post(
                f"{v1}/admin/tenants/{tenant_id}/invites",
                json={"email": f"{role}-{uuid.uuid4().hex[:8]}@example.com", "role": role},
                headers=auth_headers,
            )
            assert r.status_code == 201, r.text
            r = await client.post(
                f"{v1}/invites/{r.json()['token']}/accept",
                json={"name": f"Test {role}", "password": TEST_PASSWORD},
            )
            assert r.status_code == 200, r.text
            cache[(tenant_id, role)] = {"Authorization": f"Bearer {r.json()['access_token']}"}
        return cache[(tenant_id, role)]

    return login


@pytest.fixture
async def admin():
    async with SessionLocal() as db:
        obj = Admin(
            email=f"admin-{uuid.uuid4().hex[:8]}@example.com", password_hash=hash_password(TEST_PASSWORD)
        )
        db.add(obj)
        await db.commit()
    yield obj
    async with SessionLocal() as db:
        await db.delete(await db.get(Admin, obj.id))
        await db.commit()


class FakeQueue:
    """Records enqueued jobs instead of sending them to Redis; tests run the job function directly."""

    def __init__(self):
        self.jobs: list[tuple[str, tuple]] = []

    async def enqueue_job(self, name, *args, **kwargs):
        self.jobs.append((name, args))


@pytest.fixture(autouse=True)
def queue():
    # Autouse: no test should need a real Redis job queue.
    fake = FakeQueue()
    app.dependency_overrides[get_queue] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_queue, None)


class FakeEmbedder:
    """Deterministic bag-of-words vectors: texts sharing words are similar. No network."""

    queries: list[str] = []  # every embed_query call, across instances

    def __init__(self, provider: str):
        self.provider = provider

    @staticmethod
    def _vector(text: str) -> list[float]:
        import hashlib
        import math
        import re

        vec = [0.0] * 1536
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % 1536] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    async def embed_documents(self, docs):
        return [self._vector(f"{section or ''} {content}") for section, content in docs]

    async def embed_query(self, text):
        FakeEmbedder.queries.append(text)
        return self._vector(text)


@pytest.fixture
def fake_embeddings(monkeypatch):
    from app.services import embeddings

    calls = []

    def factory(provider, api_key):
        calls.append((provider, api_key))
        return FakeEmbedder(provider)

    monkeypatch.setattr(embeddings, "get_embedder", factory)
    FakeEmbedder.queries = []
    return calls


class FakeChatClient:
    """Echoes the last user message; records every call. Streams word by word.

    Put ChatResults in `script` to return those instead (one per call, in order), e.g. tool calls.
    """

    calls: list[dict] = []
    script: list = []
    error = None  # set to an LLMError to make calls fail
    finish_reason = "stop"

    def __init__(self, provider: str, api_key: str):
        self.provider, self.api_key = provider, api_key

    def _record(self, system, turns, cfg, tools):
        FakeChatClient.calls.append(
            {
                "system": system,
                "turns": turns,
                "settings": cfg,
                "provider": self.provider,
                "tools": tools,
                # Snapshot: the loop keeps appending to the same ToolUse.
                "rounds": list(tools.rounds) if tools else [],
                "allow_calls": tools.allow_calls if tools else None,
            }
        )
        if FakeChatClient.error:
            raise FakeChatClient.error

    def _result(self, turns):
        from app.services.llm import ChatResult

        if FakeChatClient.script:
            return FakeChatClient.script.pop(0)
        answer = "" if FakeChatClient.finish_reason == "refusal" else f"Echo: {turns[-1].content}"
        return ChatResult(answer, 11, 7, FakeChatClient.finish_reason)

    async def complete(self, system, turns, cfg, tools=None):
        self._record(system, turns, cfg, tools)
        return self._result(turns)

    async def stream(self, system, turns, cfg, tools=None):
        from app.services.llm import TextDelta

        self._record(system, turns, cfg, tools)
        result = self._result(turns)
        if result.text:
            for word in result.text.split(" "):
                yield TextDelta(word + " ")
        yield result


@pytest.fixture
def fake_chat(monkeypatch):
    from app.services import llm

    FakeChatClient.calls, FakeChatClient.error, FakeChatClient.finish_reason = [], None, "stop"
    FakeChatClient.script = []
    monkeypatch.setattr(llm, "get_chat_client", lambda provider, key: FakeChatClient(provider, key))
    return FakeChatClient
