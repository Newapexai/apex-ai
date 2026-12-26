"""Background jobs. Each runs in its own loop, so a failing or slow job cannot hold up the others."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from .clock import now

log = logging.getLogger("apex.jobs")


@dataclass
class Job:
    name: str
    label: str
    run: Callable[[], Awaitable[Any]]
    interval: Callable[[], float]
    delay: float = 0.0
    timeout: float = 300.0
    last_run: float | None = None
    last_ok: float | None = None
    last_error: str | None = None
    runs: int = 0
    failures: int = 0


class Scheduler:
    def __init__(self):
        self.jobs: dict[str, Job] = {}
        self._tasks: list[asyncio.Task[None]] = []
        self._changed = asyncio.Event()

    def add(self, name: str, label: str, run: Callable[[], Awaitable[Any]], interval: Callable[[], float] | float, delay: float = 0,
            timeout: float = 300) -> None:
        every = interval if callable(interval) else (lambda value=interval: value)
        self.jobs[name] = Job(name, label, run, every, delay, timeout)

    async def run_job(self, job: Job) -> None:
        job.last_run, job.runs = now(), job.runs + 1
        try:
            await asyncio.wait_for(job.run(), job.timeout)
            job.last_ok, job.last_error = now(), None
        except TimeoutError:
            job.failures, job.last_error = job.failures + 1, f"took longer than {job.timeout:.0f} s"
        except Exception as exc:
            job.failures, job.last_error = job.failures + 1, f"{type(exc).__name__}: {exc}"[:300]
            log.warning("job %s failed: %s", job.name, job.last_error)

    async def _loop(self, job: Job) -> None:
        await asyncio.sleep(job.delay)
        while True:
            await self.run_job(job)
            started = asyncio.get_running_loop().time()
            # Wake up when intervals change, so a new setting works at once.
            while (left := job.interval() - (asyncio.get_running_loop().time() - started)) > 0:
                try:
                    await asyncio.wait_for(self._changed.wait(), left)
                    await asyncio.sleep(0.05)
                except TimeoutError:
                    break

    def intervals_changed(self) -> None:
        self._changed.set()
        asyncio.get_running_loop().call_later(0.02, self._changed.clear)

    def start(self) -> None:
        self._tasks = [asyncio.create_task(self._loop(j), name=f"job:{j.name}") for j in self.jobs.values()]

    async def stop(self) -> None:
        for t in self._tasks:
            t.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks = []

    def status(self) -> list[dict[str, Any]]:
        return [{"name": j.name, "label": j.label, "interval_s": j.interval(), "last_run": j.last_run, "last_ok": j.last_ok,
                 "last_error": j.last_error, "runs": j.runs, "failures": j.failures} for j in self.jobs.values()]
