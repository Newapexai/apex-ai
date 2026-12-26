"""Simulated trading, backtests, forecasts, watchlists and alerts."""

from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from ..alerts.service import AlertRequest
from ..backtest.service import BacktestRequest
from ..backtest.strategy import catalogue
from ..clock import now
from ..lab.service import Horizon
from ..paper.service import OrderRequest, PaperConfig
from .deps import S

router = APIRouter(prefix="/api")


def found(value: Any, what: str) -> Any:
    if not value:
        raise HTTPException(404, f"{what} not found")
    return value


# --- paper trading --------------------------------------------------------------------------------------
@router.get("/paper")
async def portfolio(s: S) -> dict[str, Any]:
    return {**await s.paper.portfolio(), "open_orders": s.paper.open_orders()}


@router.get("/paper/performance")
async def performance(s: S) -> dict[str, Any]:
    return s.paper.performance()


@router.get("/paper/history")
async def history(s: S) -> dict[str, Any]:
    return s.paper.history()


@router.post("/paper/preview")
async def preview(body: OrderRequest, s: S) -> dict[str, Any]:
    return await s.paper.preview(body)


@router.post("/paper/orders", status_code=201)
async def place(body: OrderRequest, s: S) -> dict[str, Any]:
    return await s.paper.place(body)


@router.delete("/paper/orders/{order_id}")
async def cancel(order_id: int, s: S) -> dict[str, bool]:
    return {"cancelled": found(await s.paper.cancel(order_id), "Open order")}


class Reset(BaseModel):
    starting_cash: float | None = Field(None, ge=100, le=1e9)


@router.post("/paper/reset")
async def reset(body: Reset, s: S) -> dict[str, Any]:
    await s.paper.reset(body.starting_cash)
    return await portfolio(s)


@router.get("/paper/config")
async def paper_config(s: S) -> PaperConfig:
    return s.paper.config()


@router.put("/paper/config")
async def save_paper_config(body: PaperConfig, s: S) -> PaperConfig:
    return s.paper.save_config(body)


# --- backtests ------------------------------------------------------------------------------------------
@router.get("/backtests/catalogue")
async def backtest_catalogue() -> dict[str, Any]:
    return catalogue()


@router.get("/backtests")
async def backtests(s: S) -> list[dict[str, Any]]:
    return s.backtests.list()


@router.post("/backtests")
async def run_backtest(body: BacktestRequest, s: S) -> dict[str, Any]:
    return await s.backtests.run(body)


@router.get("/backtests/{run_id}")
async def backtest(run_id: int, s: S) -> dict[str, Any]:
    return found(s.backtests.get(run_id), "Backtest")


@router.delete("/backtests/{run_id}")
async def delete_backtest(run_id: int, s: S) -> dict[str, bool]:
    return {"deleted": found(s.backtests.delete(run_id), "Backtest")}


# --- lab ------------------------------------------------------------------------------------------------
class ForecastRequest(BaseModel):
    asset_id: str
    horizon: Horizon = "7d"
    use_ai: bool = True


class AutoConfig(BaseModel):
    enabled: bool
    use_ai: bool
    assets: list[str] = Field(max_length=20)
    horizons: list[Horizon] = Field(max_length=3)


@router.get("/lab")
async def lab(s: S) -> dict[str, Any]:
    return s.lab.overview()


@router.get("/lab/predictions")
async def predictions(s: S, limit: Annotated[int, Query(ge=1, le=500)] = 100, before: int | None = None) -> list[dict[str, Any]]:
    return s.lab.predictions(limit, before)


@router.post("/lab/forecast", status_code=201)
async def forecast(body: ForecastRequest, s: S) -> dict[str, Any]:
    return await s.lab.forecast(body.asset_id, body.horizon, body.use_ai)


@router.post("/lab/resolve")
async def resolve(s: S) -> dict[str, int]:
    return {"resolved": await s.lab.resolve()}


@router.put("/lab/auto")
async def lab_auto(body: AutoConfig, s: S) -> dict[str, Any]:
    for a in body.assets:
        await s.market.asset(a)
    s.db.set_setting("lab_auto", body.model_dump())
    return s.lab.auto_config()


# --- watchlists -----------------------------------------------------------------------------------------
class Name(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class Order(BaseModel):
    asset_ids: list[str] = Field(max_length=500)


def _lists(s: S) -> list[dict[str, Any]]:
    items: dict[int, list[dict[str, Any]]] = {}
    for i in s.db.query("SELECT * FROM watchlist_items ORDER BY position, added_at"):
        items.setdefault(i["watchlist_id"], []).append(i)
    return [{**w, "items": items.get(w["id"], [])} for w in s.db.query("SELECT * FROM watchlists ORDER BY is_favorites DESC, position, id")]


@router.get("/watchlists")
async def watchlists(s: S) -> list[dict[str, Any]]:
    return _lists(s)


@router.post("/watchlists", status_code=201)
async def create_list(body: Name, s: S) -> list[dict[str, Any]]:
    s.db.execute("INSERT INTO watchlists (name, position) VALUES (?, (SELECT COALESCE(MAX(position),0)+1 FROM watchlists))", (body.name.strip(),))
    return _lists(s)


@router.patch("/watchlists/{list_id}")
async def rename_list(list_id: int, body: Name, s: S) -> list[dict[str, Any]]:
    found(s.db.execute("UPDATE watchlists SET name=? WHERE id=?", (body.name.strip(), list_id)), "Watchlist")
    return _lists(s)


@router.delete("/watchlists/{list_id}")
async def delete_list(list_id: int, s: S) -> list[dict[str, Any]]:
    found(s.db.execute("DELETE FROM watchlists WHERE id=? AND is_favorites=0", (list_id,)), "Watchlist")
    return _lists(s)


@router.put("/watchlists/{list_id}/items/{asset_id}")
async def add_item(list_id: int, asset_id: str, s: S) -> list[dict[str, Any]]:
    found(s.db.one("SELECT 1 FROM watchlists WHERE id=?", (list_id,)), "Watchlist")
    ref = await s.market.asset(asset_id)
    s.db.execute("INSERT OR IGNORE INTO watchlist_items VALUES (?,?,?,?,(SELECT COALESCE(MAX(position),0)+1 FROM watchlist_items WHERE watchlist_id=?),?)",
                 (list_id, ref.id, ref.symbol, ref.name, list_id, now()))
    return _lists(s)


@router.delete("/watchlists/{list_id}/items/{asset_id}")
async def remove_item(list_id: int, asset_id: str, s: S) -> list[dict[str, Any]]:
    s.db.execute("DELETE FROM watchlist_items WHERE watchlist_id=? AND asset_id=?", (list_id, asset_id))
    return _lists(s)


@router.put("/watchlists/{list_id}/order")
async def reorder(list_id: int, body: Order, s: S) -> list[dict[str, Any]]:
    with s.db.transaction():
        for position, asset_id in enumerate(body.asset_ids):
            s.db.execute("UPDATE watchlist_items SET position=? WHERE watchlist_id=? AND asset_id=?", (position, list_id, asset_id))
    return _lists(s)


# --- quotes for lists -----------------------------------------------------------------------------------
@router.get("/quotes")
async def quotes(s: S, ids: Annotated[str, Query(max_length=6000)]) -> dict[str, Any]:
    """Quotes for up to 60 assets. An asset without a price gets an error instead of a number."""
    import asyncio

    from ..market.service import UnknownAsset
    from ..net.cache import DataUnavailable
    wanted = list(dict.fromkeys(a for a in ids.split(",") if a))[:60]
    results = await asyncio.gather(*(s.market.quote(a) for a in wanted), return_exceptions=True)
    out: dict[str, Any] = {}
    for a, r in zip(wanted, results, strict=True):
        if isinstance(r, DataUnavailable | UnknownAsset):
            out[a] = {"error": str(r)}
        elif isinstance(r, BaseException):
            raise r
        else:
            out[a] = r
    return out


# --- alerts ---------------------------------------------------------------------------------------------
@router.get("/alerts")
async def alerts(s: S) -> dict[str, Any]:
    return {"alerts": s.alerts.list(), **s.alerts.history()}


@router.post("/alerts", status_code=201)
async def create_alert(body: AlertRequest, s: S) -> dict[str, Any]:
    return await s.alerts.create(body)


class Enabled(BaseModel):
    enabled: bool


@router.patch("/alerts/{alert_id}")
async def toggle_alert(alert_id: int, body: Enabled, s: S) -> dict[str, bool]:
    return {"enabled": body.enabled, "ok": found(s.alerts.set_enabled(alert_id, body.enabled), "Alert")}


@router.delete("/alerts/{alert_id}")
async def delete_alert(alert_id: int, s: S) -> dict[str, bool]:
    return {"deleted": found(s.alerts.delete(alert_id), "Alert")}


@router.post("/alerts/read")
async def read_alerts(s: S) -> dict[str, bool]:
    s.alerts.mark_read()
    return {"ok": True}
