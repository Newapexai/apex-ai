import asyncio
import json
import secrets
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any
from weakref import WeakKeyDictionary

from redis.asyncio import Redis
from redis.exceptions import RedisError

from .config import settings
from .errors import TooMany

_clients: "WeakKeyDictionary[asyncio.AbstractEventLoop, Redis]" = WeakKeyDictionary()


def redis() -> Redis:
    loop = asyncio.get_running_loop()
    if loop not in _clients:
        _clients[loop] = Redis.from_url(settings().redis_url, decode_responses=True)
    return _clients[loop]


async def rate_limit(name: str, limit: int, window_s: int, message: str = "Too many requests. Please wait a moment.") -> None:
    key = f"rl:{name}"
    async with redis().pipeline(transaction=True) as p:
        count, _ = await p.incr(key).expire(key, window_s, nx=True).execute()
    if count > limit:
        raise TooMany(message)


_RELEASE = "if redis.call('get',KEYS[1])==ARGV[1] then return redis.call('del',KEYS[1]) end return 0"
_RENEW = "if redis.call('get',KEYS[1])==ARGV[1] then return redis.call('expire',KEYS[1],ARGV[2]) end return 0"


@asynccontextmanager
async def lock(name: str, ttl_s: int = 30) -> AsyncIterator[bool]:
    """Yields False when somebody else holds the lock. While it is held it is renewed, so the time to live can be short:
    when a process dies in the middle of a job, another one takes over within ttl_s seconds."""
    token, key = secrets.token_hex(8), f"lock:{name}"
    held = bool(await redis().set(key, token, nx=True, ex=ttl_s))

    async def renew() -> None:
        while True:
            await asyncio.sleep(ttl_s / 3)
            try:
                await redis().eval(_RENEW, 1, key, token, ttl_s)
            except RedisError:
                pass  # tried again before the time is over

    task = asyncio.create_task(renew()) if held else None
    try:
        yield held
    finally:
        if task:
            task.cancel()
            await redis().eval(_RELEASE, 1, key, token)


async def cached(key: str, ttl_s: int, load: Callable[[], Awaitable[Any]]) -> Any:
    hit = await redis().get(f"c:{key}")
    if hit is not None:
        return json.loads(hit)
    value = await load()
    await redis().set(f"c:{key}", json.dumps(value), ex=ttl_s)
    return value


async def publish(channel: str, message: dict[str, Any]) -> None:
    await redis().publish(channel, json.dumps(message, default=str))
