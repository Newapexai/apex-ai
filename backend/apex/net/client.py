"""HTTP client for upstream providers: rate budget, retries, circuit breaker and health."""

import asyncio
import json
import random
import re
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx

from ..clock import now
from ..db import Database

USER_AGENT = "ApexAI/1.0 (personal market dashboard)"
MAX_BODY = 25 * 1024 * 1024


class ProviderError(Exception):
    """Base for every upstream failure, so callers can move on to the next provider."""


class ProviderUnavailable(ProviderError):
    """Timeouts, connection errors, 5xx, or an open circuit."""


class RateLimited(ProviderError):
    """The provider's limit, or our own budget for it, is used up."""


class BadResponse(ProviderError):
    """The provider answered, but not with what its documentation promises."""


@dataclass
class ProviderSpec:
    name: str
    label: str
    base_url: str
    per_minute: float
    per_day: int | None = None
    headers: dict[str, str] = field(default_factory=dict)
    params: dict[str, str] = field(default_factory=dict)
    burst: int = 0
    timeout: float = 12.0
    needs_key: bool = False
    has_key: bool = False
    used_for: str = ""
    secrets: tuple[str, ...] = ()

    @property
    def configured(self) -> bool:
        return self.has_key or not self.needs_key


class ProviderClient:
    FAILURES_TO_OPEN = 3
    COOLDOWN_BASE = 30.0
    COOLDOWN_MAX = 900.0

    def __init__(self, spec: ProviderSpec, http: httpx.AsyncClient, db: Database | None = None,
                 sleep: Callable[[float], Any] = asyncio.sleep, monotonic: Callable[[], float] = time.monotonic):
        self.spec = spec
        self._http = http
        self._db = db
        self._sleep = sleep
        self._mono = monotonic
        self._capacity = float(spec.burst or max(3, spec.per_minute // 6))
        self._max_wait = max(6.0, 60 / spec.per_minute + 1)
        self._tokens = self._capacity
        self._refilled = monotonic()
        self._failures = 0
        self._trips = 0
        self._open_until = 0.0
        self._latencies: deque[float] = deque(maxlen=20)
        self.last_success: float | None = None
        self.last_error: str | None = None
        self.last_error_at: float | None = None

    # --- budget -----------------------------------------------------------------------------------------
    def _day(self) -> str:
        return datetime.now(UTC).strftime("%Y-%m-%d")

    def calls_today(self) -> int:
        if not self._db:
            return 0
        row = self._db.one("SELECT calls FROM provider_usage WHERE provider=? AND day=?", (self.spec.name, self._day()))
        return row["calls"] if row else 0

    def _count_call(self) -> None:
        if self._db:
            self._db.execute(
                "INSERT INTO provider_usage VALUES (?,?,1) ON CONFLICT(provider,day) DO UPDATE SET calls=calls+1",
                (self.spec.name, self._day()))

    async def _take_token(self) -> None:
        if self.spec.per_day and self.calls_today() >= self.spec.per_day:
            raise RateLimited(f"{self.spec.label}: daily budget of {self.spec.per_day} calls is used up")
        rate = self.spec.per_minute / 60
        t = self._mono()
        self._tokens = min(self._capacity, self._tokens + (t - self._refilled) * rate)
        self._refilled = t
        # Tokens are reserved ahead, so the balance goes negative while callers queue up.
        wait = max(0.0, (1 - self._tokens) / rate)
        if wait > self._max_wait:
            raise RateLimited(f"{self.spec.label}: own limit of {self.spec.per_minute:g} calls a minute reached")
        self._tokens -= 1
        if wait:
            await self._sleep(wait)

    # --- circuit ----------------------------------------------------------------------------------------
    @property
    def pause_left(self) -> float:
        """Seconds to wait before a call has a chance: a pause after a refusal, or a full queue of this app's own calls."""
        t, rate = self._mono(), self.spec.per_minute / 60
        tokens = min(self._capacity, self._tokens + (t - self._refilled) * rate)
        return max(0.0, self._open_until - t, (1 - tokens) / rate - self._max_wait)

    @property
    def circuit_open(self) -> bool:
        return self._mono() < self._open_until

    def _succeeded(self, latency: float) -> None:
        self._failures = self._trips = 0
        self._latencies.append(latency)
        self.last_success = now()

    def _failed(self, message: str, cooldown: float | None = None) -> None:
        self.last_error, self.last_error_at = message, now()
        self._failures += 1
        if cooldown is not None or self._failures >= self.FAILURES_TO_OPEN:
            pause = cooldown if cooldown is not None else min(self.COOLDOWN_MAX, self.COOLDOWN_BASE * 2**self._trips)
            self._open_until = self._mono() + min(self.COOLDOWN_MAX, pause)
            self._trips += 1
            # One more failure after the pause re-opens the circuit at once.
            self._failures = self.FAILURES_TO_OPEN - 1

    def _clean(self, text: str) -> str:
        for secret in self.spec.secrets:
            text = text.replace(secret, "•••")
        return re.sub(r"(api_?key=)[^&\s]+", r"\1•••", text, flags=re.I)[:300]

    # --- requests ---------------------------------------------------------------------------------------
    async def _request(self, path: str, params: dict[str, Any] | None, retries: int) -> httpx.Response:
        if not self.spec.configured:
            raise ProviderUnavailable(f"{self.spec.label}: needs a free API key")
        if self.circuit_open:
            raise ProviderUnavailable(f"{self.spec.label}: paused after errors ({self.last_error})")
        url = path if path.startswith("http") else self.spec.base_url + path
        error = "unknown error"
        for attempt in range(retries + 1):
            await self._take_token()
            self._count_call()
            started = self._mono()
            try:
                response = await self._http.get(
                    url, params={**self.spec.params, **(params or {})} or None, timeout=self.spec.timeout,
                    headers={"User-Agent": USER_AGENT, "Accept": "application/json, */*;q=0.5", **self.spec.headers})
            except httpx.HTTPError as exc:
                error = self._clean(f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__)
            else:
                code = response.status_code
                if code == 200:
                    if len(response.content) > MAX_BODY:
                        raise BadResponse(f"{self.spec.label}: response is too large")
                    self._succeeded(self._mono() - started)
                    return response
                if code in (402, 418, 429):
                    try:
                        pause = float(response.headers["retry-after"])
                    except (KeyError, ValueError):  # no usable hint: a short pause that doubles until an answer comes
                        pause = 15.0 * 2**self._trips
                    pause = min(self.COOLDOWN_MAX, max(5.0, pause))
                    self._failed(f"HTTP {code}: rate limited", cooldown=pause)
                    raise RateLimited(f"{self.spec.label}: rate limited, retry in {pause:.0f} s")
                error = f"HTTP {code}"
                if code < 500:
                    if code in (401, 403, 451):
                        self._failed(f"HTTP {code}: access refused", cooldown=600)
                    raise BadResponse(f"{self.spec.label}: {error}")
            if attempt < retries:
                await self._sleep(0.4 * 2**attempt + random.random() * 0.2)
        self._failed(error)
        raise ProviderUnavailable(f"{self.spec.label}: {error}")

    async def get_json(self, path: str, params: dict[str, Any] | None = None, retries: int = 1) -> Any:
        response = await self._request(path, params, retries)
        try:
            return response.json()
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            self._failed("response is not JSON")
            raise BadResponse(f"{self.spec.label}: response is not JSON") from exc

    async def get_text(self, path: str, params: dict[str, Any] | None = None, retries: int = 1) -> str:
        return (await self._request(path, params, retries)).text

    async def get_bytes(self, path: str, params: dict[str, Any] | None = None, retries: int = 1) -> bytes:
        return (await self._request(path, params, retries)).content

    def health(self) -> dict[str, Any]:
        if not self.spec.configured:
            state = "needs_key"
        elif self.circuit_open:
            state = "down"
        elif self.last_success and (not self.last_error_at or self.last_success > self.last_error_at):
            state = "ok"
        elif self.last_error:
            state = "degraded"
        else:
            state = "unused"
        return {
            "name": self.spec.name, "label": self.spec.label, "state": state, "used_for": self.spec.used_for,
            "needs_key": self.spec.needs_key, "has_key": self.spec.has_key,
            "last_success": self.last_success, "last_error": self.last_error, "last_error_at": self.last_error_at,
            "latency_ms": round(sum(self._latencies) / len(self._latencies) * 1000) if self._latencies else None,
            "calls_today": self.calls_today(), "per_minute": self.spec.per_minute, "per_day": self.spec.per_day,
            "retry_in_s": round(self._open_until - self._mono()) if self.circuit_open else None,
        }
