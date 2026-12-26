"""Accounting for the simulated account. Exact decimals, pure functions, no I/O.

Average-cost method, with buying fees included in the cost. That keeps one identity true at all times:
    cash + cost of open positions == starting cash + realised profit
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import ROUND_DOWN, ROUND_HALF_EVEN, Context, Decimal, InvalidOperation
from typing import Any

MONEY = Decimal("0.00000001")
QUANTITY = Decimal("0.0000000001")
ZERO = Decimal(0)
# Tokens priced at a billionth of a dollar need more digits than the default 28 when rounded to a fixed number of places.
WIDE = Context(prec=60, traps=[InvalidOperation])
BPS = Decimal(10_000)
MAX_IMPACT = Decimal("0.25")


class OrderError(ValueError):
    """The order cannot be accepted. The message is shown to the user."""


def dec(value: Any) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


def money(value: Decimal) -> Decimal:
    return value.quantize(MONEY, rounding=ROUND_HALF_EVEN, context=WIDE)


def whole_units(value: Decimal) -> Decimal:
    """Quantities have ten decimals and are rounded down, so an order never costs more than intended."""
    return value.quantize(QUANTITY, rounding=ROUND_DOWN, context=WIDE)


@dataclass(frozen=True)
class Costs:
    fee_bps: Decimal
    slippage_bps: Decimal
    size_impact: bool = True


@dataclass(frozen=True)
class Execution:
    quote: Decimal
    price: Decimal
    quantity: Decimal
    gross: Decimal
    fee: Decimal
    slippage_cost: Decimal
    slippage_pct: Decimal

    @property
    def cash_effect(self) -> dict[str, Decimal]:
        return {"buy": -(self.gross + self.fee), "sell": self.gross - self.fee}


def impact(notional: Decimal, volume_24h: Decimal | None, liquidity: Decimal | None) -> Decimal:
    """Extra price movement caused by the order itself, as a fraction.

    A DEX pool follows its constant-product formula. For order books the usual square-root rule is used:
    an order of 1% of daily volume costs about 0.1%.
    """
    if liquidity and liquidity > 0:
        return notional / (liquidity / 2)
    if volume_24h and volume_24h > 0:
        return (notional / volume_24h).sqrt() / 100
    return ZERO


def execute(side: str, quote: Decimal, quantity: Decimal, costs: Costs, volume_24h: Decimal | None = None,
            liquidity: Decimal | None = None, limit: Decimal | None = None) -> Execution:
    if quote <= 0 or quantity <= 0:
        raise OrderError("Price and quantity must be above zero")
    slip = costs.slippage_bps / BPS
    if costs.size_impact:
        slip += impact(quote * quantity, volume_24h, liquidity)
    if slip > MAX_IMPACT:
        raise OrderError("This order is too large for the market: it would move the price by more than 25%")
    price = quote * (1 + slip) if side == "buy" else quote * (1 - slip)
    if limit is not None:
        price = min(price, limit) if side == "buy" else max(price, limit)
    gross = money(price * quantity)
    return Execution(quote=quote, price=price, quantity=quantity, gross=gross, fee=money(gross * costs.fee_bps / BPS),
                     slippage_cost=money(abs(price - quote) * quantity), slippage_pct=(price / quote - 1) * 100)


@dataclass
class Position:
    asset_id: str
    symbol: str
    quantity: Decimal = ZERO
    cost: Decimal = ZERO
    realized: Decimal = ZERO
    fees: Decimal = ZERO
    opened_at: float | None = None
    strategies: set[str] = field(default_factory=set)

    @property
    def average_cost(self) -> Decimal:
        return self.cost / self.quantity if self.quantity else ZERO

    def buy(self, quantity: Decimal, gross: Decimal, fee: Decimal, ts: float) -> Decimal:
        if self.quantity == 0:
            self.opened_at = ts
        self.quantity += quantity
        self.cost += gross + fee
        self.fees += fee
        return ZERO

    def sell(self, quantity: Decimal, gross: Decimal, fee: Decimal) -> Decimal:
        """Returns the realised profit of this sale."""
        if quantity > self.quantity:
            raise OrderError(f"Only {self.quantity.normalize():f} {self.symbol} available")
        # Closing the position takes all remaining cost, so no rounding dust is left behind.
        part = self.cost if quantity == self.quantity else money(self.cost * quantity / self.quantity)
        profit = gross - fee - part
        self.quantity -= quantity
        self.cost -= part
        self.realized += profit
        self.fees += fee
        if self.quantity == 0:
            self.opened_at = None
        return profit


def positions_from_fills(fills: Iterable[dict[str, Any]]) -> dict[str, Position]:
    """Rebuild every position from the fill history, which is the source of truth."""
    book: dict[str, Position] = {}
    for f in fills:
        p = book.setdefault(f["asset_id"], Position(f["asset_id"], f["symbol"]))
        q, gross, fee = dec(f["quantity"]), money(dec(f["price"]) * dec(f["quantity"])), dec(f["fee"])
        if f["side"] == "buy":
            p.buy(q, gross, fee, f["ts"])
            p.strategies.add(f["strategy"])
        else:
            p.sell(q, gross, fee)
    return book


def strategy_results(fills: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Realised results by strategy tag. A sale counts for the tag it carries."""
    out: dict[str, dict[str, Any]] = {}
    for f in fills:
        s = out.setdefault(f["strategy"] or "Untagged", {"fills": 0, "closed": 0, "wins": 0, "realized": ZERO, "fees": ZERO,
                                                         "best": None, "worst": None})
        s["fills"] += 1
        s["fees"] += dec(f["fee"])
        if f["side"] == "sell":
            profit = dec(f["realized_pnl"])
            s["closed"] += 1
            s["wins"] += profit > 0
            s["realized"] += profit
            s["best"] = profit if s["best"] is None else max(s["best"], profit)
            s["worst"] = profit if s["worst"] is None else min(s["worst"], profit)
    return [{"strategy": k, "fills": s["fills"], "closed": s["closed"], "win_rate": s["wins"] / s["closed"] * 100 if s["closed"] else None,
             **{x: float(s[x]) if s[x] is not None else None for x in ("realized", "fees", "best", "worst")}}
            for k, s in sorted(out.items(), key=lambda kv: -kv[1]["realized"])]
