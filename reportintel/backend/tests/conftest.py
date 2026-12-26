import asyncio
import os
import sys
import uuid
from pathlib import Path

import asyncpg
import pytest

sys.path.insert(0, str(Path(__file__).parent))
WORKER = int((os.environ.get("PYTEST_XDIST_WORKER") or "gw0")[2:])
PG = os.environ.get("RI_TEST_PG", "postgresql://reportintel@127.0.0.1:5544")
DB = f"ri_test_{WORKER}"
os.environ.update({
    "RI_DATABASE_URL": f"{PG.replace('postgresql', 'postgresql+asyncpg')}/{DB}", "RI_REDIS_URL": f"redis://127.0.0.1:{os.environ.get('RI_TEST_REDIS_PORT', '6390')}/{WORKER % 15 + 1}",
    "RI_RPC_URLS": "https://rpc.test/", "RI_JUPITER_URL": "https://jupiter.test", "RI_DEXSCREENER_URL": "https://dex.test", "RI_GECKO_URL": "https://gecko.test/api/v2",
    "RI_STRIPE_URL": "https://stripe.test", "RI_STRIPE_SECRET_KEY": "sk_test_x", "RI_STRIPE_WEBHOOK_SECRET": "whsec_test", "RI_SIGNER_URL": "https://signer.test",
    "RI_TELEGRAM_TOKEN": "123:test", "RI_TELEGRAM_URL": "https://telegram.test", "RI_TELEGRAM_ADMIN_IDS": "999", "RI_PUBLIC_URL": "https://app.test"})

import httpx  # noqa: E402
from world import World  # noqa: E402

from reportintel import db, identity, notifications  # noqa: E402
from reportintel.cache import redis  # noqa: E402
from reportintel.config import settings  # noqa: E402
from reportintel.licensing import payments  # noqa: E402
from reportintel.licensing import service as licensing  # noqa: E402
from reportintel.licensing.plans import ensure_plans  # noqa: E402
from reportintel.models import Base, Plan  # noqa: E402
from reportintel.providers.http import ProviderClient  # noqa: E402
from reportintel.providers.hub import Hub  # noqa: E402
from reportintel.signer.app import create_app as signer_app  # noqa: E402
from reportintel.signer.service import OwnRpc, Signer  # noqa: E402
from reportintel.trading.engine import Engine  # noqa: E402
from reportintel.trading.signer_client import SignerClient  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def database():
    async def make():
        c = await asyncpg.connect(f"{PG}/postgres")
        await c.execute(f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)")
        await c.execute(f"CREATE DATABASE {DB}")
        await c.close()
    asyncio.run(make())
    import subprocess
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True, cwd=Path(__file__).parents[1], capture_output=True)


@pytest.fixture(autouse=True)
async def clean(database):
    async with db.engine().begin() as c:
        from sqlalchemy import text
        # The append-only triggers would refuse this. Switching them off needs a superuser, which the product never is.
        await c.execute(text("SET LOCAL session_replication_role = replica"))
        await c.execute(text("TRUNCATE " + ", ".join(t.name for t in Base.metadata.sorted_tables) + " RESTART IDENTITY CASCADE"))
    await redis().flushdb()
    async with db.session() as s:
        await ensure_plans(s)
    yield
    await redis().aclose()
    await db.dispose()


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    """No waiting for rate limits between imitated servers."""
    init = ProviderClient.__init__

    def fast(self, *a, **k):
        init(self, *a, **k)
        self.interval_ms = 0
    monkeypatch.setattr(ProviderClient, "__init__", fast)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """No test may reach the internet, not even by mistake."""
    async def refuse(self, request):
        raise AssertionError(f"a test tried to reach {request.url.host}")
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", refuse)


@pytest.fixture
def world(monkeypatch):
    w = World()
    monkeypatch.setattr(payments, "http", lambda: httpx.AsyncClient(base_url="https://stripe.test", transport=w.transport))
    return w


@pytest.fixture
def signer(world):
    return Signer("m" * 40, ":memory:", OwnRpc(["https://rpc.test/"], world.transport))


@pytest.fixture
def signer_client(signer):
    return SignerClient(httpx.ASGITransport(app=signer_app(signer, settings().signer_secret)))


@pytest.fixture
async def engine(world, signer_client):
    e = Engine(Hub(world.transport), signer_client, notifications.queue)
    e.poll_s = 0.01
    return e


@pytest.fixture
def customer():
    async def make(telegram_id: int = 1001, plan: str | None = "PRO", days: int = 30):
        async with db.session() as s:
            c = await identity.from_telegram(s, telegram_id, f"user{telegram_id}", "Test")
            identity.accept_risk(s, c)
        if plan:
            async with db.session() as s:
                _, code = await licensing.generate(s, await s.get_one(Plan, plan), days, "test")
            async with db.session() as s:
                await licensing.activate(s, c, code)
        return c
    return make


@pytest.fixture
def key():
    return lambda: uuid.uuid4().hex
