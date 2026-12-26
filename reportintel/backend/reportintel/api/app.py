import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from sqlalchemy import func, select, text

from .. import audit, identity, log
from ..cache import redis
from ..config import settings
from ..core import Core
from ..db import dispose, session
from ..errors import AppError
from ..licensing import payments
from ..licensing.plans import ensure_plans
from ..models import Order, Position, Subscription
from ..notifications import queue
from . import admin, customer
from .deps import COOKIE

logger = logging.getLogger("reportintel.api")
REQUESTS = Counter("ri_requests_total", "Requests", ["method", "status"])
SECONDS = Histogram("ri_request_seconds", "Duration of requests")
GAUGES = {
    n: Gauge(f"ri_{n}", d)
    for n, d in (
        ("open_positions", "Open positions"),
        ("open_orders", "Orders in progress"),
        ("active_subscriptions", "Active subscriptions"),
        ("worker_up", "The worker is alive"),
        ("bot_up", "The bot is alive"),
        ("signer_up", "The signer answers"),
        ("scan_age_seconds", "Age of the last scan"),
    )
}
HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
}
MAX_BODY = 200_000


def create_app(core: Core | None = None) -> FastAPI:
    log.setup(settings().log_level)

    @asynccontextmanager
    async def life(app: FastAPI) -> AsyncIterator[None]:
        app.state.core = core or Core()
        async with session() as s:
            await ensure_plans(s)
        await redis().set("started", int(time.time()), nx=True)
        yield
        await app.state.core.close()
        await dispose()

    app = FastAPI(title="ReportIntel", lifespan=life, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def guard(request: Request, call_next: Any) -> Any:
        start = time.monotonic()
        if request.method not in ("GET", "HEAD") and request.url.path != "/api/stripe/webhook":
            # Cookies alone prove nothing about who wrote a request. A foreign page cannot send our own origin.
            if request.headers.get("origin") != settings().public_url:
                return JSONResponse({"error": "This request does not come from the dashboard."}, 403)
        if int(request.headers.get("content-length") or 0) > MAX_BODY or "chunked" in request.headers.get("transfer-encoding", ""):
            return JSONResponse({"error": "The request is too large."}, 413)
        try:
            response = await call_next(request)
        except Exception as e:
            await audit.report_error("api", e)
            response = JSONResponse({"error": "Something went wrong on our side. It was recorded."}, 500)
        for k, v in HEADERS.items():
            response.headers.setdefault(k, v)
        REQUESTS.labels(request.method, response.status_code).inc()
        SECONDS.observe(time.monotonic() - start)
        return response

    @app.exception_handler(AppError)
    async def refused(_: Request, e: AppError) -> JSONResponse:
        return JSONResponse({"error": e.message}, e.status)

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, e: RequestValidationError) -> JSONResponse:
        first = e.errors()[0]
        return JSONResponse({"error": f"{first['loc'][-1]}: {first['msg'].removeprefix('Value error, ')}"}, 422)

    app.include_router(customer.router)
    app.include_router(admin.router)

    @app.post("/api/stripe/webhook")
    async def stripe(request: Request) -> dict[str, str]:
        async with session() as s:
            result, who = await payments.handle_webhook(s, await request.body(), request.headers.get("stripe-signature", ""))
        if who and result == "activated":
            await queue(
                who,
                "subscription",
                f"paid:{time.time():.0f}",
                "✅ <b>Payment confirmed</b>\n\nYour subscription is active.",
                [[("💎 My Subscription", "sub")]],
            )
        elif who and result == "refunded":
            await queue(
                who,
                "subscription",
                f"refund:{time.time():.0f}",
                "ℹ️ Your payment was refunded. The time it paid for has ended.",
                [[("💎 My Subscription", "sub")]],
            )
        return {"result": result}

    @app.get("/api/health")
    async def health() -> JSONResponse:
        try:
            async with session() as s:
                await s.execute(text("SELECT 1"))
            await redis().ping()
            return JSONResponse({"ok": True})
        except Exception:
            return JSONResponse({"ok": False}, 503)

    @app.get("/metrics")
    async def metrics() -> PlainTextResponse:
        """For Prometheus in the internal network. The reverse proxy does not publish this path."""
        async with session() as s:
            GAUGES["open_positions"].set(await s.scalar(select(func.count()).select_from(Position).where(Position.status == "open")) or 0)
            GAUGES["open_orders"].set(
                await s.scalar(select(func.count()).select_from(Order).where(Order.status.in_(("created", "signed", "submitted")))) or 0
            )
            GAUGES["active_subscriptions"].set(
                await s.scalar(
                    select(func.count()).select_from(Subscription).where(Subscription.status == "active", Subscription.expires_at > func.now())
                )
                or 0
            )
        GAUGES["worker_up"].set(await redis().exists("beat:worker"))
        GAUGES["bot_up"].set(await redis().exists("beat:bot"))
        GAUGES["signer_up"].set(await app.state.core.signer.healthy())
        scan = (await redis().hgetall("jobs")).get("scan")
        GAUGES["scan_age_seconds"].set(time.time() - int(scan) if scan else 1e9)
        return PlainTextResponse(generate_latest().decode(), media_type=CONTENT_TYPE_LATEST)

    @app.websocket("/api/ws")
    async def live(ws: WebSocket) -> None:
        if ws.headers.get("origin") != settings().public_url:
            await ws.close(4403)
            return
        async with session() as s:
            found = await identity.by_session(s, ws.cookies.get(COOKIE))
        if not found:
            await ws.close(4401)
            return
        await ws.accept()
        sub = redis().pubsub()
        await sub.subscribe("market", f"customer:{found[0].id}")

        async def forward() -> None:
            async for m in sub.listen():
                if m["type"] == "message":
                    await ws.send_text(m["data"])

        async def watch() -> None:
            while True:
                try:
                    await asyncio.wait_for(ws.receive_text(), 60)
                except TimeoutError:
                    async with session() as s:  # a session that was ended also ends its live connection
                        if not await identity.by_session(s, ws.cookies.get(COOKIE)):
                            return
                    await ws.send_text(json.dumps({"type": "ping"}))

        jobs = [asyncio.create_task(forward()), asyncio.create_task(watch())]
        try:
            await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
        except WebSocketDisconnect:
            pass
        finally:
            for j in jobs:
                j.cancel()
            await asyncio.gather(*jobs, return_exceptions=True)
            await sub.aclose()

    return app
