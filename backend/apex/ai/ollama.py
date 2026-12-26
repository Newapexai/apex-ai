"""Client for a local Ollama server. Optional: everything else works without it."""

import json
import re
from collections.abc import AsyncIterator
from typing import Any

import httpx
import psutil

from ..clock import now
from ..config import Settings
from ..db import Database

# (minimum memory in GB, model, download size in GB)
RECOMMENDED = [(30, "qwen3:14b", 9.3), (15, "qwen3:8b", 5.2), (7.5, "qwen3:4b", 2.5), (0, "qwen3:1.7b", 1.4)]


class AIUnavailable(Exception):
    pass


class Ollama:
    def __init__(self, settings: Settings, http: httpx.AsyncClient, db: Database):
        self.url, self.preferred = settings.ollama_url.rstrip("/"), settings.ollama_model
        self.http, self.db = http, db
        self._status: tuple[float, dict[str, Any]] | None = None

    async def status(self, refresh: bool = False) -> dict[str, Any]:
        if self._status and not refresh and now() - self._status[0] < 30:
            return self._status[1]
        memory = psutil.virtual_memory().total / 1024**3
        advice = next({"model": m, "download_gb": s} for low, m, s in RECOMMENDED if memory >= low)
        out: dict[str, Any] = {"enabled": self.db.get_setting("ai_enabled", True), "available": False, "model": None, "models": [],
                               "memory_gb": round(memory, 1), "recommended": advice, "error": None}
        try:
            r = await self.http.get(f"{self.url}/api/tags", timeout=3)
            r.raise_for_status()
            models = [{"name": m["name"], "size_gb": round(m.get("size", 0) / 1e9, 1), "parameters": (m.get("details") or {}).get("parameter_size")}
                      for m in r.json()["models"] if "embed" not in m["name"]]
            out["models"] = models
            wanted = self.db.get_setting("ai_model") or self.preferred
            names = [m["name"] for m in models]
            chosen = next((n for n in names if wanted and (n == wanted or n.split(":")[0] == wanted)), None)
            if not chosen and models:
                fits = [m for m in models if m["size_gb"] < memory * 0.6] or models
                chosen = max(fits, key=lambda m: m["size_gb"])["name"]
            out["model"] = chosen
            if not chosen:
                out["error"] = f"Ollama is running but has no model. Install one with: ollama pull {advice['model']}"
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            out["error"] = f"Ollama is not running at {self.url}"
        out["available"] = bool(out["model"] and out["enabled"])
        self._status = (now(), out)
        return out

    async def _ready(self) -> str:
        status = await self.status()
        if not status["available"]:
            raise AIUnavailable(status["error"] or "AI is switched off in Settings")
        return status["model"]

    @staticmethod
    def _body(model: str, messages: list[dict[str, str]], **extra: Any) -> dict[str, Any]:
        return {"model": model, "messages": messages, "think": False, "keep_alive": "10m",
                "options": {"temperature": 0.2, "num_ctx": 8192, "num_predict": 700}, **extra}

    async def stream(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        """Text pieces as they arrive. Reasoning that a model prints between <think> tags is dropped."""
        model = await self._ready()
        hidden, pending = False, ""
        try:
            async with self.http.stream("POST", f"{self.url}/api/chat", json=self._body(model, messages, stream=True),
                                        timeout=httpx.Timeout(300, connect=5)) as r:
                if r.status_code != 200:
                    await r.aread()
                    raise AIUnavailable(f"Ollama answered with HTTP {r.status_code}: {r.text[:200]}")
                async for line in r.aiter_lines():
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if data.get("error"):
                        raise AIUnavailable(f"Ollama: {data['error']}")
                    pending += (data.get("message") or {}).get("content") or ""
                    while True:
                        tag = "</think>" if hidden else "<think>"
                        at = pending.find(tag)
                        if at >= 0:
                            if not hidden and at:
                                yield pending[:at]
                            pending, hidden = pending[at + len(tag):], not hidden
                            continue
                        # Keep a possible half-received tag for the next piece.
                        keep = next((n for n in range(len(tag) - 1, 0, -1) if pending.endswith(tag[:n])), 0)
                        ready, pending = pending[:len(pending) - keep], pending[len(pending) - keep:]
                        if ready and not hidden:
                            yield ready
                        break
                if pending and not hidden:
                    yield pending
        except (httpx.HTTPError, json.JSONDecodeError) as exc:
            self._status = None
            raise AIUnavailable(f"The local model stopped answering ({type(exc).__name__})") from exc

    async def structured(self, messages: list[dict[str, str]], schema: dict[str, Any]) -> dict[str, Any]:
        """One JSON object that follows `schema`."""
        model = await self._ready()
        try:
            r = await self.http.post(f"{self.url}/api/chat", json=self._body(model, messages, stream=False, format=schema),
                                     timeout=httpx.Timeout(300, connect=5))
            r.raise_for_status()
            text = "".join((json.loads(x).get("message") or {}).get("content", "") for x in r.text.splitlines() if x.strip())
            text = re.sub(r"(?s)<think>.*?</think>", "", text)
            value = json.loads(text)
        except (httpx.HTTPError, ValueError) as exc:
            raise AIUnavailable(f"The local model gave no usable answer ({type(exc).__name__})") from exc
        if not isinstance(value, dict):
            raise AIUnavailable("The local model gave no usable answer")
        return value
