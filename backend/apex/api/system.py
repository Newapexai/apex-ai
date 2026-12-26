"""Status, settings, live events, devices, push, backup and export."""

import asyncio
import csv
import io
import json
from typing import Any, Literal

import segno
from cryptography import x509
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from .. import __version__
from ..clock import iso, now
from ..container import INTERVALS, UI_DEFAULTS
from ..market.hours import market_status
from ..security import COOKIE, SESSION_DAYS, lan_addresses
from ..tls import fingerprint, host_names
from .deps import S, local_only

router = APIRouter(prefix="/api")


@router.get("/health")
async def health() -> dict[str, str]:
    return {"app": "apex-ai", "status": "ok", "version": __version__}


@router.get("/status")
async def status(s: S, request: Request) -> dict[str, Any]:
    providers = [c.health() for c in s.providers.clients.values()]
    return {"version": __version__, "mode": s.settings.data_mode, "synthetic": s.settings.simulated, "time": now(), "market": market_status(),
            "providers": providers, "jobs": s.jobs.status(), "ai": await s.ollama.status(), "local": request.state.local,
            "unread_alerts": s.alerts.history(1)["unread"],
            "online": any(p["state"] == "ok" for p in providers) or not any(p["last_error"] for p in providers)}


@router.get("/events")
async def events(s: S, request: Request) -> StreamingResponse:
    queue = s.events.subscribe()
    token = None if request.state.local else request.cookies.get(COOKIE)

    async def stream():
        try:
            yield "retry: 3000\n\n"
            while not await request.is_disconnected():
                try:
                    event = await asyncio.wait_for(queue.get(), 20)
                    if event["topic"] == "devices" and not (request.state.local or s.access.device(token)):
                        return  # this device was removed while it was listening
                    yield f"data: {json.dumps(event)}\n\n"
                except TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            s.events.unsubscribe(queue)
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})


# --- settings -------------------------------------------------------------------------------------------
class UISettings(BaseModel):
    tone: Literal["charcoal", "graphite", "black"] = "charcoal"
    direction: Literal["green-red", "blue-orange", "red-green"] = "green-red"
    density: Literal["compact", "comfortable"] = "compact"
    motion: bool = True
    analyst_open: bool = True
    nav_open: bool = True
    activity_open: bool = False


class Widget(BaseModel):
    id: str = Field(pattern="^[a-z-]{1,40}$")
    size: Literal["s", "m", "l"] = "m"
    visible: bool = True


class Layout(BaseModel):
    widgets: list[Widget] = Field(max_length=60)


@router.get("/settings")
async def settings(s: S) -> dict[str, Any]:
    saved = s.db.get_setting("intervals", {})
    return {"ui": {**UI_DEFAULTS, **s.db.get_setting("ui", {})},
            "intervals": {k: {"value": saved.get(k, d), "default": d, "min": lo, "max": hi} for k, (d, lo, hi) in INTERVALS.items()},
            "layouts": s.db.get_setting("layouts", {})}


@router.put("/settings/ui")
async def save_ui(body: UISettings, s: S) -> dict[str, Any]:
    s.db.set_setting("ui", body.model_dump())
    return body.model_dump()


@router.put("/settings/intervals")
async def save_intervals(body: dict[str, int], s: S) -> dict[str, Any]:
    for name, value in body.items():
        if name not in INTERVALS:
            raise HTTPException(422, f"Unknown interval '{name[:40]}'")
        _, low, high = INTERVALS[name]
        if not low <= value <= high:
            raise HTTPException(422, f"{name} must be between {low} and {high} seconds")
    s.db.set_setting("intervals", {**s.db.get_setting("intervals", {}), **body})
    s.jobs.intervals_changed()
    return (await settings(s))["intervals"]


@router.put("/settings/layout/{device}")
async def save_layout(device: Literal["desktop", "mobile"], body: Layout, s: S) -> dict[str, Any]:
    s.db.set_setting("layouts", {**s.db.get_setting("layouts", {}), device: body.model_dump()["widgets"]})
    return s.db.get_setting("layouts")


@router.post("/providers/{name}/test")
async def test_provider(name: str, s: S) -> dict[str, Any]:
    """One real call to a provider, so the user can see whether it answers from this network."""
    from ..net.client import ProviderError
    p, client = s.providers, s.providers.clients.get(name)
    if not client:
        raise HTTPException(404, "Unknown provider")
    today = int(now())
    checks = {
        "binance": lambda: p.binance.candles("BTC", "1d", today - 5 * 86400, today), "coinbase": lambda: p.coinbase.candles("BTC", "1d", today - 5 * 86400, today),
        "kraken": lambda: p.kraken.candles("BTC", "1d", today - 5 * 86400, today), "coingecko": p.coingecko.global_stats,
        "coinpaprika": p.coinpaprika.global_stats, "coincap": p.coincap.markets, "dexscreener": lambda: p.dexscreener.search("PEPE"),
        "geckoterminal": p.geckoterminal.trending, "yahoo": lambda: p.yahoo.quote("AAPL"),
        "stooq": lambda: p.stooq.candles("AAPL", "1d", today - 12 * 86400, today),
        "alphavantage": lambda: p.alphavantage.candles("AAPL", "1d", today - 12 * 86400, today), "feargreed": p.feargreed.index,
        "rss": s.news.refresh, "gdelt": lambda: client.get_json("/api/v2/doc/doc", {"query": "bitcoin", "mode": "ArtList", "format": "json", "maxrecords": 5})}
    try:
        result = await checks[name]()
        ok, message = bool(result), "Answered with valid data" if result else "Answered without data"
        if name == "rss":
            ok, message = result["feeds_ok"] > 0, f"{result['feeds_ok']} of {result['feeds']} feeds answered"
    except ProviderError as exc:
        ok, message = False, str(exc)
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        ok, message = False, "Answered in an unexpected format"
    return {"ok": ok, "message": message, "health": client.health()}


# --- devices --------------------------------------------------------------------------------------------
class PairRequest(BaseModel):
    code: str = Field(min_length=4, max_length=20)
    name: str = Field("", max_length=60)


@router.get("/access/me")
async def me(request: Request) -> dict[str, Any]:
    device = request.state.device
    return {"local": request.state.local, "paired": bool(device), "device": device["name"] if device else None}


@router.post("/access/pair")
async def pair(body: PairRequest, s: S, request: Request, response: Response) -> dict[str, bool]:
    try:
        token = s.access.pair(body.code, body.name)
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    s.events.publish("devices")
    response.set_cookie(COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True, samesite="strict", secure=request.state.secure, path="/")
    return {"paired": True}


@router.post("/access/code", dependencies=[Depends(local_only)])
async def pairing_code(s: S) -> dict[str, Any]:
    st, code = s.settings, s.access.new_code()
    near = [*(addresses := lan_addresses(st.lan_address)), host_names()[-1]] if st.lan else []  # the name survives a new address from the router
    bases = [f"https://{h}" for h in st.extra_hosts] + [f"https://{h}:{st.lan_port}" for h in near]
    links = [{"url": f"{base}/pair#{code['code']}"} for base in bases]
    ca, file = None, st.cert_dir / "apex-ca.crt"
    if st.lan and file.is_file() and addresses:
        ca = {"url": f"https://{addresses[0]}:{st.lan_port}/apex-ca.crt", "fingerprint": fingerprint(x509.load_pem_x509_certificate(file.read_bytes()))}
    for link in [*links, *([ca] if ca else [])]:
        link["qr"] = segno.make(link["url"], error="m").svg_inline(scale=4, border=2, dark="#16181a", light="#f2efe9")
    return {**code, "links": links, "ca": ca, "ready": bool(links)}


@router.get("/access/devices")
async def devices(s: S) -> list[dict[str, Any]]:
    return s.access.devices()


@router.delete("/access/devices/{device_id}")
async def revoke(device_id: int, s: S, request: Request) -> dict[str, bool]:
    if not request.state.local and request.state.device["id"] != device_id:
        raise HTTPException(403, "Only available on the PC itself")
    revoked = s.access.revoke(device_id)
    s.events.publish("devices")
    return {"revoked": revoked}


# --- push -----------------------------------------------------------------------------------------------
class Endpoint(BaseModel):
    endpoint: str = Field(max_length=1000)


@router.get("/push")
async def push_info(s: S) -> dict[str, Any]:
    return {"public_key": s.push.public_key(), "subscriptions": s.push.count()}


@router.post("/push/subscribe")
async def push_subscribe(body: dict[str, Any], s: S, request: Request) -> dict[str, int]:
    s.push.subscribe(body, request.state.device["id"] if request.state.device else None)
    return {"subscriptions": s.push.count()}


@router.post("/push/unsubscribe")
async def push_unsubscribe(body: Endpoint, s: S) -> dict[str, int]:
    s.push.unsubscribe(body.endpoint)
    return {"subscriptions": s.push.count()}


@router.post("/push/test")
async def push_test(s: S) -> dict[str, int]:
    return {"delivered": await s.push.send("APEX AI", "Notifications work on this device.")}


# --- backup and export ----------------------------------------------------------------------------------
@router.get("/backup", dependencies=[Depends(local_only)])
async def backup(s: S) -> FileResponse:
    stamp = iso(now()).replace(":", "").replace("-", "")
    path = await asyncio.to_thread(s.db.backup, s.settings.data_dir / "backups" / f"manual-{stamp}.db")
    return FileResponse(path, filename=f"apex-ai-backup-{stamp}.db", media_type="application/vnd.sqlite3")


EXPORTS = {
    "fills": "SELECT ts, symbol, asset_id, side, quantity, quote_price, price, fee, slippage_cost, realized_pnl, strategy, quote_source, synthetic FROM paper_fills ORDER BY id",
    "orders": "SELECT created_at, closed_at, symbol, asset_id, side, type, quantity, limit_price, status, strategy, note FROM paper_orders ORDER BY id",
    "equity": "SELECT account_id, ts, equity, cash, complete FROM paper_equity ORDER BY account_id, ts",
    "predictions": "SELECT p.*, o.resolved_at, o.price AS actual_price, o.actual_return, o.actual_direction, o.correct FROM predictions p "
                   "LEFT JOIN prediction_outcomes o ON o.prediction_id=p.id ORDER BY p.id",
    "alerts": "SELECT ts, kind, title, body FROM alert_events ORDER BY id",
    "watchlists": "SELECT w.name AS list, i.symbol, i.name, i.asset_id FROM watchlist_items i JOIN watchlists w ON w.id=i.watchlist_id ORDER BY w.id, i.position",
}
TIMES = {"ts", "created_at", "closed_at", "due_at", "resolved_at", "price_as_of"}


def safe_cell(value: Any) -> Any:
    """Spreadsheets run cells that start with these characters as formulas."""
    return f"'{value}" if (isinstance(value, str) and value[:1] in "=+@\t\r") or (isinstance(value, str) and value[:1] == "-" and not _is_number(value)) else value


def _is_number(text: str) -> bool:
    try:
        float(text)
        return True
    except ValueError:
        return False


@router.get("/export/{what}")
async def export(what: Literal["fills", "orders", "equity", "predictions", "alerts", "watchlists"], s: S, format: Literal["csv", "json"] = "csv") -> Response:
    rows = [{k: iso(v) if k in TIMES and v else v for k, v in r.items()} for r in s.db.query(EXPORTS[what])]
    name = f"apex-{'simulated-' if s.settings.simulated else ''}{what}.{format}"
    headers = {"Content-Disposition": f'attachment; filename="{name}"'}
    if format == "json":
        return Response(json.dumps(rows, indent=2), media_type="application/json", headers=headers)
    out = io.StringIO()
    if rows:
        writer = csv.DictWriter(out, rows[0].keys())
        writer.writeheader()
        writer.writerows({k: safe_cell(v) for k, v in r.items()} for r in rows)
    return Response("\ufeff" + out.getvalue(), media_type="text/csv; charset=utf-8", headers=headers)
