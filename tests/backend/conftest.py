import httpx
import pytest

from apex import clock
from apex.config import Settings
from apex.db import Database
from apex.market.service import MarketService
from apex.net.cache import Cache
from apex.providers import registry
from apex.testing.simulator import Simulator


@pytest.fixture(autouse=True)
def _present():
    yield
    clock.travel(0)


@pytest.fixture
def settings(tmp_path):
    return Settings(_env_file=None, data_dir=tmp_path, data_mode="simulated", background_jobs=False)


@pytest.fixture
def db(settings):
    database = Database(settings.db_path)
    yield database
    database.close()


@pytest.fixture
def sim():
    return Simulator()


class FakeTime:
    """Lets rate limits and pauses run without waiting."""

    def __init__(self):
        self.t = 0.0
        self.slept = []

    def monotonic(self):
        return self.t

    async def sleep(self, seconds):
        self.slept.append(seconds)
        self.t += seconds


@pytest.fixture
def fake_time():
    return FakeTime()


@pytest.fixture
async def providers(settings, db, sim, fake_time):
    async with httpx.AsyncClient(transport=sim.transport()) as http:
        yield registry.build(settings, http, db, sleep=fake_time.sleep, monotonic=fake_time.monotonic)


@pytest.fixture
def cache(db):
    return Cache(db, synthetic=True)


@pytest.fixture
def market(settings, db, cache, providers):
    return MarketService(settings, db, cache, providers)
