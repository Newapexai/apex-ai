"""HTTP with everything a free public API needs: a rate limit shared by all processes, retries, a pause after repeated
failures, and health figures for the admin dashboard."""

import asyncio
import random
import time
from typing import Any

import httpx

from ..cache import redis
from ..errors import Unavailable

# Reserves the next free slot for a provider and returns how many milliseconds to wait for it.
_SLOT = """local t=redis.call('time'); local now=t[1]*1000+math.floor(t[2]/1000)
local next=tonumber(redis.call('get',KEYS[1]) or '0'); if next<now then next=now end
if next-now>tonumber(ARGV[2]) then return -1 end
redis.call('set',KEYS[1],next+tonumber(ARGV[1]),'PX',60000); return next-now"""
MAX_QUEUE_MS = 15_000
OPEN_AFTER, OPEN_FOR_S = 6, 60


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
        wait = await redis().eval(_SLOT, 1, f"p:{self.name}:slot", self.interval_ms, MAX_QUEUE_MS)
        if wait < 0:
            raise Unavailable(f"{self.name} is busy.")
        if wait:
            await asyncio.sleep(wait / 1000)

    async def _note(self, ok: bool, ms: float, error: str = "") -> None:
        k = f"p:{self.name}:stats"
        p = redis().pipeline(transaction=False)
        p.hincrby(k, "ok" if ok else "failed", 1)
        p.hset(k, mapping={"last_ok" if ok else "last_failure": int(time.time()), "ms" if ok else "error": round(ms) if ok else error[:200]})
        if ok:
            p.delete(f"p:{self.name}:row")
        else:
            p.incr(f"p:{self.name}:row")
            p.expire(f"p:{self.name}:row", 300)
        row = (await p.execute())[-2 if not ok else -1]
        if not ok and row >= OPEN_AFTER:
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
                after = r.headers.get("retry-after", "")
                pause = max(pause, min(int(after), 10)) if after.isdigit() else pause
            except (httpx.HTTPError, ValueError) as e:
                error = type(e).__name__
            await self._note(False, 0, error)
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
