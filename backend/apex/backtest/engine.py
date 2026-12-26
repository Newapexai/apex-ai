"""Event-driven, long-only portfolio backtest.

Order of events for each bar, chosen so that nothing uses information from its own future:
  1. orders decided at an earlier close fill at this bar's open, with slippage and fee (exits before entries)
  2. stops and targets are checked against this bar's range; a gap fills at the open; if both a stop and a
     target were touched, the stop is assumed to have come first
  3. the portfolio is valued at the close
  4. the rules are evaluated at the close; what they decide waits for the next bar
"""

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

from ..quant import risk
from .strategy import Bars, Strategy, signals


@dataclass
class Trade:
    asset_id: str
    entry_ts: int
    entry_price: float
    quantity: float
    cost: float
    signal_ts: int
    exit_ts: int | None = None
    exit_price: float | None = None
    proceeds: float | None = None
    pnl: float | None = None
    return_pct: float | None = None
    bars: int = 0
    reason: str = ""


@dataclass
class _Holding:
    trade: Trade
    peak: float
    stop: float | None
    target: float | None


def run(series: dict[str, Bars], strategy: Strategy, start: int, cash: float, fee_bps: float, slippage_bps: float, position_pct: float,
        max_positions: int, per_year: int) -> dict[str, Any]:
    """`series` holds arrays ts/open/high/low/close/volume per asset, including warm-up bars before `start`."""
    fee, slip = fee_bps / 1e4, slippage_bps / 1e4
    initial = cash
    entry = {a: signals(strategy.entry, b) for a, b in series.items()}
    leave = {a: signals(strategy.exit, b) for a, b in series.items()}
    index = {a: {int(t): i for i, t in enumerate(b["ts"])} for a, b in series.items()}
    timeline = sorted({int(t) for b in series.values() for t in b["ts"] if t >= start})
    holdings: dict[str, _Holding] = {}
    to_buy: dict[str, int] = {}
    to_sell: dict[str, int] = {}
    last_close: dict[str, float] = {}
    trades: list[Trade] = []
    curve: list[float] = []
    exposure: list[float] = []

    def close_trade(asset: str, price: float, ts: int, reason: str) -> None:
        nonlocal cash
        t = holdings.pop(asset).trade
        t.exit_ts, t.exit_price, t.reason = ts, price, reason
        t.proceeds = price * t.quantity * (1 - fee)
        t.pnl = t.proceeds - t.cost
        t.return_pct = (t.proceeds / t.cost - 1) * 100
        cash += t.proceeds
        trades.append(t)

    for ts in timeline:
        present = [(a, index[a][ts]) for a in series if ts in index[a]]
        for a, i in present:
            if a in to_sell:
                del to_sell[a]
                if a in holdings:
                    close_trade(a, float(series[a]["open"][i]) * (1 - slip), ts, "exit rule")
        equity_open = cash + sum(h.trade.quantity * last_close[a] for a, h in holdings.items())
        for a, i in present:
            if a not in to_buy:
                continue
            decided = to_buy.pop(a)
            if a in holdings or len(holdings) >= max_positions:
                continue
            price = float(series[a]["open"][i]) * (1 + slip)
            budget = min(equity_open * position_pct / 100, cash)
            if budget < 1e-6 * initial:
                continue
            quantity = budget / (price * (1 + fee))
            cash -= budget
            trade = Trade(a, ts, price, quantity, budget, decided)
            holdings[a] = _Holding(trade, price, price * (1 - strategy.stop_loss_pct / 100) if strategy.stop_loss_pct else None,
                                   price * (1 + strategy.take_profit_pct / 100) if strategy.take_profit_pct else None)
        for a, i in present:
            b, h = series[a], holdings.get(a)
            last_close[a] = float(b["close"][i])
            if h is None:
                continue
            h.trade.bars += 1
            opened, high, low = float(b["open"][i]), float(b["high"][i]), float(b["low"][i])
            stop, why = h.stop, "stop loss"
            if strategy.trailing_stop_pct:
                trail = h.peak * (1 - strategy.trailing_stop_pct / 100)
                if stop is None or trail > stop:
                    stop, why = trail, "trailing stop"
            if stop is not None and low <= stop:
                close_trade(a, min(opened, stop) * (1 - slip), ts, why)
            elif h.target is not None and high >= h.target:
                close_trade(a, max(opened, h.target), ts, "take profit")
            else:
                h.peak = max(h.peak, high)
        for a, i in present:
            h = holdings.get(a)
            if h and (leave[a][i] or (strategy.max_bars and h.trade.bars >= strategy.max_bars)):
                to_sell[a] = ts
            elif not h and entry[a][i]:
                to_buy[a] = ts
        invested = sum(h.trade.quantity * last_close[a] for a, h in holdings.items())
        curve.append(cash + invested)
        exposure.append(invested / curve[-1] if curve[-1] > 0 else 0.0)

    open_at_end = len(holdings)
    for a in list(holdings):
        close_trade(a, last_close[a] * (1 - slip), timeline[-1], "end of test")
    if curve:
        curve[-1] = cash
    bench = benchmark(series, timeline, initial, fee, slip)
    return {"timeline": timeline, "equity": curve, "benchmark": bench, "trades": [asdict(t) for t in trades], "open_at_end": open_at_end,
            "metrics": metrics(np.array(curve), trades, initial, per_year, exposure),
            "benchmark_metrics": metrics(np.array(bench), [], initial, per_year, None)}


def benchmark(series: dict[str, Bars], timeline: list[int], cash: float, fee: float, slip: float) -> list[float]:
    """Equal amounts in every asset, bought at its first open in the test and held, with the same costs."""
    if not timeline:
        return []
    total = np.zeros(len(timeline))
    share = cash / len(series)
    clock = np.array(timeline)
    for b in series.values():
        inside = b["ts"] >= timeline[0]
        ts, opens, closes = b["ts"][inside], b["open"][inside], b["close"][inside]
        value = np.full(len(timeline), share)
        if ts.size:
            quantity = share / (opens[0] * (1 + slip) * (1 + fee))
            where = np.searchsorted(ts, clock, side="right") - 1
            held = where >= 0
            value[held] = quantity * closes[where[held]]
            value[-1] = quantity * closes[-1] * (1 - slip) * (1 - fee)
        total += value
    return [float(x) for x in total]


def metrics(equity: np.ndarray, trades: list[Trade], initial: float, per_year: int, exposure: list[float] | None) -> dict[str, Any]:
    if equity.size == 0:
        return {}
    full = np.r_[initial, equity]
    rets = risk.returns(full)
    dd = risk.max_drawdown(full)
    years = equity.size / per_year
    final = float(equity[-1])
    wins, losses = [t for t in trades if t.pnl > 0], [t for t in trades if t.pnl <= 0]
    gross_loss = -sum(t.pnl for t in losses)
    return {
        "final": final, "total_return": (final / initial - 1) * 100,
        "annual_return": ((final / initial) ** (1 / years) - 1) * 100 if years >= 0.25 and final > 0 else None,
        "max_drawdown": dd["pct"] if dd else 0.0, "volatility": float(np.std(rets, ddof=1) * np.sqrt(per_year) * 100) if rets.size > 20 else None,
        "sharpe": risk.sharpe(rets, per_year) if rets.size >= 60 else None, "sortino": risk.sortino(rets, per_year) if rets.size >= 60 else None,
        "trades": len(trades), "win_rate": len(wins) / len(trades) * 100 if trades else None,
        "average_return": float(np.mean([t.return_pct for t in trades])) if trades else None,
        "average_win": float(np.mean([t.return_pct for t in wins])) if wins else None,
        "average_loss": float(np.mean([t.return_pct for t in losses])) if losses else None,
        "profit_factor": sum(t.pnl for t in wins) / gross_loss if gross_loss > 0 else None,
        "average_bars": float(np.mean([t.bars for t in trades])) if trades else None,
        "exposure": float(np.mean(exposure) * 100) if exposure else None}
