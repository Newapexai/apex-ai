"""HTTP with everything a free public API needs: a rate limit shared by all processes, retries, a pause after repeated
failures, and health figures for the admin dashboard."""

import asyncio
import random
import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

import httpx

from ..cache import redis
from ..errors import Unavailable

# Who goes first when a provider allows only a few requests. A purchase or a stop-loss never waits behind the scanner.
TRADE, CUSTOMER, BACKGROUND = 0, 1, 2
_lane: ContextVar[int] = ContextVar("lane", default=CUSTOMER)
LONGEST_WAIT_S = {TRADE: 15, CUSTOMER: 15, BACKGROUND: 90}

# A trade reserves the next free slot and gets its waiting time. The others take a slot only when one is free at this moment;
# otherwise they get a negative number, the milliseconds until they should ask again. A waiting customer leaves a mark that holds the scanner back.
_SLOT = """local t=redis.call('time'); local now=t[1]*1000+math.floor(t[2]/1000)
local next=math.max(tonumber(redis.call('get',KEYS[1]) or '0'),now); local wait=next-now
local free=wait==0
if ARGV[2]=='2' and redis.call('exists',KEYS[2])==1 then free=false end
if ARGV[2]=='0' or free then redis.call('set',KEYS[1],next+tonumber(ARGV[1]),'PX',60000); return wait end
if ARGV[2]=='1' then redis.call('set',KEYS[2],1,'PX',wait+400) end
return -math.max(wait,20)"""
OPEN_AFTER, OPEN_FOR_S = 6, 60


@contextmanager
def lane(which: int) -> Iterator[None]:
    """Everything that is requested inside, also by tasks started there, goes in this lane."""
    token = _lane.set(which)
    try:
        yield
    finally:
        _lane.reset(token)


def in_trade() -> bool:
    return _lane.get() == TRADE


def _until_free(headers: httpx.Headers) -> float:
    """Seconds until the provider accepts requests again: from Retry-After, or from the end of the window as Jupiter sends it. At most ten."""
    after, reset = headers.get("retry-after", ""), headers.get("x-ratelimit-reset", "")
    wait = float(after) if after.isdigit() else 0.0
    if reset.isdigit() and int(reset) > 1_000_000_000:
        wait = max(wait, int(reset) - time.time() + 0.2)
    return min(max(wait, 1.0), 10.0)


class ProviderClient:
    def __init__(
        self,
        name: str,
        base_url: str,
        per_second: float,
        headers: dict[str, str] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float = 12,
    ):
        self.name, self.interval_ms = name, int(1000 / per_second)
        self.http = httpx.AsyncClient(
            base_url=base_url,
            headers={"User-Agent": "reportintel/0.1", "Accept": "application/json", **(headers or {})},
            timeout=timeout,
            transport=transport,
        )

    async def _slot(self) -> None:
        if await redis().exists(f"p:{self.name}:open"):
            raise Unavailable(f"{self.name} is paused after repeated failures.")
        lane = _lane.get()
        end = time.monotonic() + LONGEST_WAIT_S[lane]
        while True:
            wait = await redis().eval(_SLOT, 2, f"p:{self.name}:slot", f"p:{self.name}:want", self.interval_ms, lane)
            if time.monotonic() + abs(wait) / 1000 > end:
                raise Unavailable(f"{self.name} is busy.")
            await asyncio.sleep((wait if wait >= 0 else -wait + random.random() * 30) / 1000)
            if wait >= 0:
                return

    async def _note(self, ok: bool, ms: float, error: str = "", trouble: bool = True) -> None:
        """A rate limit is no outage: it must not pause the provider for everybody, or a busy minute would hold up a stop-loss."""
        k = f"p:{self.name}:stats"
        p = redis().pipeline(transaction=False)
        p.hincrby(k, "ok" if ok else "failed", 1)
        p.hset(k, mapping={"last_ok" if ok else "last_failure": int(time.time()), "ms" if ok else "error": round(ms) if ok else error[:200]})
        if ok:
            p.delete(f"p:{self.name}:row")
        elif trouble:
            p.incr(f"p:{self.name}:row")
            p.expire(f"p:{self.name}:row", 300)
        row = (await p.execute())[-2 if not ok else -1]
        if not ok and trouble and row >= OPEN_AFTER:
            await redis().set(f"p:{self.name}:open", 1, ex=OPEN_FOR_S)

    async def request(self, method: str, path: str, *, params: dict[str, Any] | None = None, body: Any = None, tries: int = 3) -> Any:
        error = ""
        for attempt in range(tries):
            await self._slot()
            start, pause = time.monotonic(), 0.4 * 2**attempt + random.random() * 0.2
            try:
                r = await self.http.request(method, path, params=params, json=body)
                if r.status_code < 400:
                    data = r.json()
                    await self._note(True, (time.monotonic() - start) * 1000)
                    return data
                error = f"HTTP {r.status_code}"
                if r.status_code not in (408, 425, 429) and r.status_code < 500:
                    # The service works, it just refuses this request. That says nothing about its health.
                    raise Unavailable(f"{self.name} refused the request ({error}).")
                if r.status_code == 429:
                    pause = max(pause, _until_free(r.headers))
            except (httpx.HTTPError, ValueError) as e:
                error = type(e).__name__
            await self._note(False, 0, error, trouble=error != "HTTP 429")
            if attempt < tries - 1:
                await asyncio.sleep(pause)
        raise Unavailable(f"{self.name} does not answer ({error}).")

    async def get(self, path: str, **params: Any) -> Any:
        return await self.request("GET", path, params={k: v for k, v in params.items() if v is not None})

    async def close(self) -> None:
        await self.http.aclose()


async def health() -> list[dict[str, Any]]:
    out = []
    async for key in redis().scan_iter("p:*:stats"):
        name = key.split(":", 1)[1].rsplit(":", 1)[0]
        out.append({"name": name, "paused": bool(await redis().exists(f"p:{name}:open")), **(await redis().hgetall(key))})
    return sorted(out, key=lambda x: x["name"])
