import fakeredis.aioredis
import pytest
import pytest_asyncio


@pytest_asyncio.fixture
async def fake_redis():
    client = fakeredis.aioredis.FakeRedis(decode_responses=True)
    try:
        yield client
    finally:
        await client.aclose()


@pytest.fixture
def patch_redis(monkeypatch, fake_redis):
    monkeypatch.setattr("app.bot.handlers.get_redis", lambda: fake_redis)
    return fake_redis
