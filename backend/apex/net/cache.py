"""Cache with fallback chains. Every value leaves here with a Provenance."""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from ..clock import now
from ..db import Database
from ..models import Provenance
from .client import ProviderError

log = logging.getLogger("apex.cache")


class DataUnavailable(Exception):
    """Every provider failed and there is no earlier value to show."""

    def __init__(self, what: str, reasons: list[str]):
        self.what, self.reasons = what, reasons
        super().__init__(f"{what}: not available right now. " + "; ".join(reasons))


@dataclass
class Source:
    name: str
    load: Callable[[], Awaitable[Any]]
    delay_minutes: int = 0
    note: str = ""
    as_of: Callable[[Any], float | None] = lambda _: None


@dataclass
class Cached:
    value: Any
    provenance: Provenance


class Cache:
    def __init__(self, db: Database, synthetic: bool = False):
        self._db = db
        self._synthetic = synthetic
        self._memory: dict[str, dict[str, Any]] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._retry_after: dict[str, tuple[float, list[str]]] = {}

    def _read(self, key: str) -> dict[str, Any] | None:
        entry = self._memory.get(key)
        if entry is None:
            row = self._db.one("SELECT * FROM cache WHERE key=?", (key,))
            if row:
                meta = json.loads(row["note"] or "{}")
                entry = {"value": json.loads(row["value"]), "source": row["source"], "fetched_at": row["fetched_at"],
                         "as_of": row["as_of"], "delay": meta.get("delay", 0), "note": meta.get("note", "")}
                self._memory[key] = entry
        return entry

    def _write(self, key: str, entry: dict[str, Any]) -> None:
        self._memory[key] = entry
        self._db.execute(
            "INSERT OR REPLACE INTO cache VALUES (?,?,?,?,?,?)",
            (key, json.dumps(entry["value"]), entry["source"], entry["fetched_at"], entry["as_of"],
             json.dumps({"delay": entry["delay"], "note": entry["note"]})))

    def _wrap(self, entry: dict[str, Any], ttl: float, stale: bool = False, reason: str = "") -> Cached:
        age = now() - entry["fetched_at"]
        status = "stale" if stale else "delayed" if entry["delay"] else "live" if age <= max(ttl, 5) else "cached"
        note = "; ".join(x for x in (entry["note"], reason) if x)
        return Cached(entry["value"], Provenance(
            source=entry["source"], fetched_at=entry["fetched_at"], as_of=entry["as_of"], status=status,
            delay_minutes=entry["delay"], note=note, synthetic=self._synthetic))

    async def fetch(self, key: str, ttl: float, chain: list[Source], what: str, max_stale: float = 7 * 86400) -> Cached:
        """Return a fresh value, else walk the chain, else the last good value marked stale.

        Loaders must return JSON-serialisable values, so that what is stored equals what is returned.
        """
        entry = self._read(key)
        if entry and now() - entry["fetched_at"] < ttl:
            return self._wrap(entry, ttl)
        async with self._locks.setdefault(key, asyncio.Lock()):
            entry = self._read(key)
            if entry and now() - entry["fetched_at"] < ttl:
                return self._wrap(entry, ttl)
            until, reasons = self._retry_after.get(key, (0.0, []))
            if now() >= until:
                reasons = []
                for source in chain:
                    try:
                        value = await source.load()
                    except ProviderError as exc:
                        reasons.append(str(exc))
                        continue
                    except (KeyError, TypeError, ValueError, IndexError, AttributeError) as exc:
                        log.warning("%s changed its format for %s: %r", source.name, what, exc)
                        reasons.append(f"{source.name}: unexpected response format")
                        continue
                    if value is None or value == [] or value == {}:
                        reasons.append(f"{source.name}: no data")
                        continue
                    self._retry_after.pop(key, None)
                    entry = {"value": value, "source": source.name, "fetched_at": now(), "as_of": source.as_of(value),
                             "delay": source.delay_minutes, "note": source.note}
                    self._write(key, entry)
                    return self._wrap(entry, ttl)
                # Do not hammer providers that just failed.
                self._retry_after[key] = (now() + min(20.0, max(5.0, ttl / 2)), reasons)
            if entry and now() - entry["fetched_at"] < max_stale:
                return self._wrap(entry, ttl, stale=True, reason=reasons[0] if reasons else "")
            raise DataUnavailable(what, reasons or ["no provider is configured"])

    def peek(self, key: str) -> Cached | None:
        """The stored value without any network call."""
        entry = self._read(key)
        return self._wrap(entry, 60) if entry else None

    def prune(self, older_than: float = 30 * 86400) -> None:
        limit = now() - older_than
        self._db.execute("DELETE FROM cache WHERE fetched_at<?", (limit,))
        self._memory = {k: v for k, v in self._memory.items() if v["fetched_at"] >= limit}
