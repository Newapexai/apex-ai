"""The simulated account: orders, matching and performance. Nothing here can reach a real market."""

import asyncio
import logging
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from pydantic import BaseModel, Field

from ..clock import now
from ..db import Database
from ..events import EventBus
from ..market.hours import market_status
from ..market.service import MarketService, UnknownAsset, split_id
from ..models import Quote
from ..net.cache import DataUnavailable
from ..quant import risk
from .ledger import ZERO, Costs, Execution, OrderError, Position, dec, execute, positions_from_fills, strategy_results, whole_units

log = logging.getLogger("apex.paper")
MAX_AGE = {"crypto": 300, "dex": 300, "stock": 45 * 60, "etf": 45 * 60}
CLOSED_MARKET_BUFFER = Decimal("1.05")


class PaperConfig(BaseModel):
    starting_cash: float = Field(100_000, ge=100, le=1_000_000_000)
    fee_crypto_bps: float = Field(10, ge=0, le=500)
    fee_dex_bps: float = Field(30, ge=0, le=1000)
    fee_stock_bps: float = Field(1, ge=0, le=500)
    slippage_bps: float = Field(5, ge=0, le=500)
    size_impact: bool = True


class OrderRequest(BaseModel):
    asset_id: str
    side: Literal["buy", "sell"]
    type: Literal["market", "limit"] = "market"
    quantity: str | None = Field(None, max_length=40)
    amount: str | None = Field(None, max_length=40, description="Spend this much, instead of a quantity")
    limit_price: str | None = Field(None, max_length=40)
    strategy: str = Field("", max_length=60)
    note: str = Field("", max_length=300)


def _positive(text: str | None, what: str) -> Decimal:
    try:
        value = Decimal((text or "").replace(",", "").strip())
    except InvalidOperation:
        raise OrderError(f"{what} is not a number") from None
    if not value.is_finite() or value <= 0:
        raise OrderError(f"{what} must be above zero")
    if value > Decimal("1e18"):
        raise OrderError(f"{what} is too large")
    return value


class PaperService:
    def __init__(self, db: Database, market: MarketService, events: EventBus):
        self.db, self.market, self.events = db, market, events
        self._lock = asyncio.Lock()
        if not db.one("SELECT 1 FROM paper_accounts WHERE closed_at IS NULL"):
            self._open_account(self.config().starting_cash)

    # --- account ----------------------------------------------------------------------------------------
    def config(self) -> PaperConfig:
        return PaperConfig(**self.db.get_setting("paper", {}))

    def save_config(self, config: PaperConfig) -> PaperConfig:
        self.db.set_setting("paper", config.model_dump())
        return config

    def _open_account(self, cash: float) -> None:
        amount = str(dec(cash))
        account = self.db.execute("INSERT INTO paper_accounts (created_at, starting_cash, cash) VALUES (?,?,?)", (now(), amount, amount))
        self.db.execute("INSERT INTO paper_equity VALUES (?,?,?,?,1)", (account, now(), amount, amount))

    @property
    def account(self) -> dict[str, Any]:
        return self.db.one("SELECT * FROM paper_accounts WHERE closed_at IS NULL ORDER BY id DESC LIMIT 1")

    async def reset(self, starting_cash: float | None = None) -> None:
        """Start again. The old account stays in the database for reference."""
        async with self._lock:
            config = self.config()
            if starting_cash is not None:
                config = self.save_config(PaperConfig(**{**config.model_dump(), "starting_cash": starting_cash}))
            with self.db.transaction():
                self.db.execute("UPDATE paper_orders SET status='cancelled', closed_at=?, note='Account reset' WHERE status='open'", (now(),))
                self.db.execute("UPDATE paper_accounts SET closed_at=? WHERE closed_at IS NULL", (now(),))
                self._open_account(config.starting_cash)
        self.events.publish("paper", {"kind": "reset"})

    def fills(self) -> list[dict[str, Any]]:
        return self.db.query("SELECT * FROM paper_fills WHERE account_id=? ORDER BY ts, id", (self.account["id"],))

    def positions(self) -> dict[str, Position]:
        return {k: p for k, p in positions_from_fills(self.fills()).items() if p.quantity > 0}

    def open_orders(self) -> list[dict[str, Any]]:
        return self.db.query("SELECT * FROM paper_orders WHERE account_id=? AND status='open' ORDER BY created_at DESC", (self.account["id"],))

    def _available(self, without_order: int | None = None) -> tuple[Decimal, dict[str, Decimal]]:
        """Cash and quantities that open orders have not already reserved."""
        cash = dec(self.account["cash"])
        held = {k: p.quantity for k, p in self.positions().items()}
        for o in self.open_orders():
            if o["id"] == without_order:
                continue
            if o["side"] == "buy":
                cash -= dec(o["reserved_cash"])
            else:
                held[o["asset_id"]] = held.get(o["asset_id"], ZERO) - dec(o["quantity"])
        return cash, held

    # --- pricing ----------------------------------------------------------------------------------------
    def _costs(self, kind: str) -> Costs:
        c = self.config()
        fee = {"crypto": c.fee_crypto_bps, "dex": c.fee_dex_bps}.get(kind, c.fee_stock_bps)
        return Costs(dec(fee), dec(c.slippage_bps), c.size_impact)

    async def _quote(self, asset_id: str) -> tuple[Quote, Decimal | None]:
        """A quote that is fresh enough to trade on, and the pool liquidity for DEX tokens."""
        kind, _ = split_id(asset_id)
        if kind == "index":
            raise OrderError("An index cannot be traded. Use an ETF such as SPY or QQQ.")
        try:
            quote = await self.market.quote(asset_id)
        except DataUnavailable as exc:
            raise OrderError(f"No current price: {exc}") from exc
        except UnknownAsset as exc:
            raise OrderError(str(exc)) from exc
        prov = quote.provenance
        if prov.status == "stale" or (now() - prov.fetched_at) > 600:
            raise OrderError(f"The last price is {int(prov.age_s // 60)} minutes old. Orders need a current price.")
        if kind in ("stock", "etf") and market_status()["open"] and prov.age_s > MAX_AGE[kind]:
            raise OrderError("The last stock price is too old to trade on")
        liquidity = None
        if kind == "dex":
            pair, _ = await self.market.dex_pair(asset_id)
            if not pair.liquidity:
                raise OrderError("The liquidity of this pool is unknown, so a realistic fill cannot be simulated")
            liquidity = dec(pair.liquidity)
        return quote, liquidity

    def _execute(self, side: str, quote: Quote, quantity: Decimal, liquidity: Decimal | None, limit: Decimal | None = None) -> Execution:
        dollars = None if quote.volume_24h is None else dec(quote.volume_24h) * (1 if quote.kind in ("crypto", "dex") else dec(quote.price))
        return execute(side, dec(quote.price), quantity, self._costs(quote.kind), dollars, liquidity, limit)

    def _quantity(self, req: OrderRequest, quote: Quote, liquidity: Decimal | None, limit: Decimal | None) -> Decimal:
        if (req.quantity is None) == (req.amount is None):
            raise OrderError("Give either a quantity or an amount")
        if req.quantity is not None:
            quantity = whole_units(_positive(req.quantity, "Quantity"))
        else:
            amount = _positive(req.amount, "Amount")
            base = limit or dec(quote.price)
            costs = self._costs(quote.kind)
            guess = self._execute(req.side, quote, amount / base, liquidity)
            unit = min(guess.price, limit) if limit and req.side == "buy" else limit or guess.price
            fee = costs.fee_bps / 10_000
            # An amount to buy includes the fee, so "spend 1,000" never costs more than 1,000.
            quantity = whole_units(amount / (unit * (1 + fee)) if req.side == "buy" else amount / unit)
        if quantity <= 0:
            raise OrderError("The order is too small")
        return quantity

    # --- orders -----------------------------------------------------------------------------------------
    async def preview(self, req: OrderRequest) -> dict[str, Any]:
        quote, liquidity = await self._quote(req.asset_id)
        limit = _positive(req.limit_price, "Limit price") if req.type == "limit" else None
        quantity = self._quantity(req, quote, liquidity, limit)
        waits = req.type == "limit" and (dec(quote.price) > limit if req.side == "buy" else dec(quote.price) < limit)
        status = market_status()
        closed = quote.kind in ("stock", "etf") and not status["open"]
        reference = quote.model_copy(update={"price": float(limit)}) if waits else quote
        ex = self._execute(req.side, reference, quantity, liquidity, limit)
        cash, held = self._available()
        total = ex.gross + ex.fee if req.side == "buy" else ex.gross - ex.fee
        problem = ""
        if req.side == "buy" and total > cash:
            problem = f"Needs {total:,.2f} USD, but only {cash:,.2f} USD is available"
        elif req.side == "sell" and quantity > held.get(req.asset_id, ZERO):
            problem = f"Only {held.get(req.asset_id, ZERO).normalize():f} {quote.symbol} is available to sell"
        return {
            "simulated": True, "symbol": quote.symbol, "quantity": str(quantity), "quote": quote.price, "price": float(ex.price),
            "gross": float(ex.gross), "fee": float(ex.fee), "slippage_cost": float(ex.slippage_cost), "slippage_pct": float(ex.slippage_pct),
            "total": float(total), "cash_after": float(cash - total if req.side == "buy" else cash + total), "problem": problem,
            "waits_for": "market open" if closed else "limit price" if waits else None, "next_open": status["next_open"] if closed else None,
            "provenance": quote.provenance.model_dump()}

    async def place(self, req: OrderRequest) -> dict[str, Any]:
        quote, liquidity = await self._quote(req.asset_id)
        limit = _positive(req.limit_price, "Limit price") if req.type == "limit" else None
        quantity = self._quantity(req, quote, liquidity, limit)
        closed = quote.kind in ("stock", "etf") and not market_status()["open"]
        async with self._lock:
            cash, held = self._available()
            reserve = ZERO
            if req.side == "sell":
                if quantity > held.get(req.asset_id, ZERO):
                    raise OrderError(f"Only {held.get(req.asset_id, ZERO).normalize():f} {quote.symbol} is available to sell")
            else:
                reference = quote if limit is None else quote.model_copy(update={"price": float(limit)})
                ex = self._execute("buy", reference, quantity, liquidity, limit)
                reserve = ex.gross + ex.fee
                if closed and limit is None:
                    reserve = (reserve * CLOSED_MARKET_BUFFER).quantize(Decimal("0.01"))
                if reserve > cash:
                    raise OrderError(f"Needs {reserve:,.2f} USD, but only {cash:,.2f} USD is available")
            order_id = self.db.execute(
                "INSERT INTO paper_orders (account_id, asset_id, symbol, side, type, quantity, limit_price, status, strategy, note, "
                "reserved_cash, created_at) VALUES (?,?,?,?,?,?,?,'open',?,?,?,?)",
                (self.account["id"], req.asset_id, quote.symbol, req.side, req.type, str(quantity), str(limit) if limit else None,
                 req.strategy.strip(), req.note.strip(), str(reserve), now()))
            order = self.db.one("SELECT * FROM paper_orders WHERE id=?", (order_id,))
            if not closed and self._touched(order, quote, first=True):
                self._fill(order, quote, liquidity)
        await self.record_equity()
        self.events.publish("paper", {"kind": "order", "order_id": order_id})
        return self.db.one("SELECT * FROM paper_orders WHERE id=?", (order_id,))

    @staticmethod
    def _touched(order: dict[str, Any], quote: Quote, first: bool = False) -> bool:
        if order["type"] == "market":
            return True
        observed = quote.provenance.as_of or quote.provenance.fetched_at
        if not first and observed < order["created_at"]:
            return False  # a price from before the order existed cannot fill it
        price, limit = dec(quote.price), dec(order["limit_price"])
        return price <= limit if order["side"] == "buy" else price >= limit

    def _fill(self, order: dict[str, Any], quote: Quote, liquidity: Decimal | None) -> bool:
        """Fill in one transaction, or reject when the account no longer covers it."""
        quantity, limit = dec(order["quantity"]), dec(order["limit_price"]) if order["limit_price"] else None
        with self.db.transaction():
            try:
                ex = self._execute(order["side"], quote, quantity, liquidity, limit)
                account = self.account
                cash = dec(account["cash"]) + ex.cash_effect[order["side"]]
                free, _ = self._available(without_order=order["id"])
                if order["side"] == "buy" and free + ex.cash_effect["buy"] < 0:
                    raise OrderError("Not enough virtual cash at the fill price")
                position = positions_from_fills(self.fills()).get(order["asset_id"]) or Position(order["asset_id"], order["symbol"])
                if order["side"] == "buy":
                    realized = position.buy(quantity, ex.gross, ex.fee, now())
                else:
                    realized = position.sell(quantity, ex.gross, ex.fee)
            except OrderError as exc:
                self.db.execute("UPDATE paper_orders SET status='rejected', closed_at=?, note=? WHERE id=?", (now(), str(exc), order["id"]))
                return False
            prov = quote.provenance
            self.db.execute(
                "INSERT INTO paper_fills (order_id, account_id, asset_id, symbol, side, quantity, quote_price, price, fee, slippage_cost, "
                "realized_pnl, strategy, quote_source, quote_as_of, synthetic, ts) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (order["id"], account["id"], order["asset_id"], order["symbol"], order["side"], str(quantity), str(ex.quote), str(ex.price),
                 str(ex.fee), str(ex.slippage_cost), str(realized), order["strategy"], prov.source, prov.as_of or prov.fetched_at,
                 int(prov.synthetic), now()))
            self.db.execute("UPDATE paper_accounts SET cash=? WHERE id=?", (str(cash), account["id"]))
            self.db.execute("UPDATE paper_orders SET status='filled', closed_at=? WHERE id=?", (now(), order["id"]))
        return True

    async def cancel(self, order_id: int) -> bool:
        async with self._lock:
            changed = self.db.execute("UPDATE paper_orders SET status='cancelled', closed_at=? WHERE id=? AND status='open'", (now(), order_id))
        if changed:
            self.events.publish("paper", {"kind": "cancel", "order_id": order_id})
        return bool(changed)

    async def match(self) -> int:
        """Try to fill waiting orders at current prices."""
        filled = 0
        is_open = market_status()["open"]
        for order in reversed(self.open_orders()):
            kind, _ = split_id(order["asset_id"])
            if kind in ("stock", "etf") and not is_open:
                continue
            try:
                quote, liquidity = await self._quote(order["asset_id"])
            except OrderError as exc:
                log.info("order %s waits: %s", order["id"], exc)
                continue
            async with self._lock:
                current = self.db.one("SELECT * FROM paper_orders WHERE id=? AND status='open'", (order["id"],))
                if not current or not self._touched(current, quote):
                    continue
                if kind in ("stock", "etf") and (quote.provenance.as_of or quote.provenance.fetched_at) < current["created_at"]:
                    continue  # wait for a trade that happened after the order
                ok = self._fill(current, quote, liquidity)
            filled += ok
            self.events.publish("paper", {"kind": "fill" if ok else "reject", "order_id": order["id"], "symbol": order["symbol"],
                                          "side": order["side"], "quantity": order["quantity"]})
        if filled:
            await self.record_equity()
        return filled

    # --- valuation --------------------------------------------------------------------------------------
    async def portfolio(self) -> dict[str, Any]:
        account, positions = self.account, self.positions()
        quotes = await asyncio.gather(*(self.market.quote(a) for a in positions), return_exceptions=True)
        fills = self.fills()
        rows, value, cost, complete = [], ZERO, ZERO, True
        for (asset_id, p), q in zip(positions.items(), quotes, strict=True):
            if isinstance(q, Quote):
                price, prov, change = dec(q.price), q.provenance.model_dump(), q.change_pct
            elif isinstance(q, DataUnavailable | UnknownAsset):
                last = next(f for f in reversed(fills) if f["asset_id"] == asset_id)
                price, prov, change, complete = dec(last["price"]), None, None, False
            else:
                raise q
            worth = p.quantity * price
            value += worth
            cost += p.cost
            rows.append({"asset_id": asset_id, "symbol": p.symbol, "quantity": str(p.quantity.normalize()), "average_cost": float(p.average_cost),
                         "price": float(price), "value": float(worth), "cost": float(p.cost), "unrealized": float(worth - p.cost),
                         "unrealized_pct": float((worth / p.cost - 1) * 100) if p.cost else None, "change_24h": change,
                         "opened_at": p.opened_at, "strategies": sorted(s for s in p.strategies if s), "provenance": prov})
        cash = dec(account["cash"])
        equity, start = cash + value, dec(account["starting_cash"])
        for r in rows:
            r["weight"] = r["value"] / float(equity) * 100 if equity else 0.0
        available, _ = self._available()
        realized = sum((dec(f["realized_pnl"]) for f in fills), ZERO)
        midnight = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        before = self.db.one("SELECT equity FROM paper_equity WHERE account_id=? AND ts<? ORDER BY ts DESC LIMIT 1", (account["id"], midnight))
        day_base = dec(before["equity"]) if before else start
        return {
            "simulated": True, "synthetic": self.market.settings.simulated, "currency": account["currency"], "opened_at": account["created_at"],
            "starting_cash": float(start), "cash": float(cash), "available_cash": float(available), "positions_value": float(value),
            "equity": float(equity), "realized": float(realized), "unrealized": float(value - cost),
            "fees": float(sum((dec(f["fee"]) for f in fills), ZERO)), "total_return": float(equity - start),
            "total_return_pct": float((equity / start - 1) * 100), "day_change": float(equity - day_base),
            "day_change_pct": float((equity / day_base - 1) * 100) if day_base else None, "complete": complete,
            "positions": sorted(rows, key=lambda r: -r["value"])}

    async def record_equity(self) -> None:
        p = await self.portfolio()
        self.db.execute("INSERT OR REPLACE INTO paper_equity VALUES (?,?,?,?,?)", (
            self.account["id"], now(), str(p["equity"]), str(p["cash"]), int(p["complete"])))

    def performance(self) -> dict[str, Any]:
        account = self.account
        rows = self.db.query("SELECT ts, equity, complete FROM paper_equity WHERE account_id=? ORDER BY ts", (account["id"],))
        values = [float(r["equity"]) for r in rows]
        daily: dict[int, float] = {}
        for r, v in zip(rows, values, strict=True):
            daily[int(r["ts"] // 86400)] = v
        dd, series = risk.max_drawdown(values), risk.drawdown_series(values)
        step = max(1, len(rows) // 1500)
        keep = sorted({*range(0, len(rows), step), len(rows) - 1})
        fills = self.fills()
        closed = [float(f["realized_pnl"]) for f in fills if f["side"] == "sell"]
        gains, losses = sum(x for x in closed if x > 0), -sum(x for x in closed if x < 0)
        return {
            "equity": [{"ts": rows[i]["ts"], "equity": values[i], "drawdown": float(series[i])} for i in keep],
            "max_drawdown": dd["pct"] if dd else 0.0, "sharpe": risk.sharpe(risk.returns(list(daily.values())), 365), "days": len(daily),
            "closed_trades": len(closed), "win_rate": sum(x > 0 for x in closed) / len(closed) * 100 if closed else None,
            "profit_factor": gains / losses if losses else None, "strategies": strategy_results(fills)}

    def history(self, limit: int = 200) -> dict[str, Any]:
        account = self.account["id"]
        return {"orders": self.db.query("SELECT * FROM paper_orders WHERE account_id=? ORDER BY id DESC LIMIT ?", (account, limit)),
                "fills": self.db.query("SELECT * FROM paper_fills WHERE account_id=? ORDER BY id DESC LIMIT ?", (account, limit))}
