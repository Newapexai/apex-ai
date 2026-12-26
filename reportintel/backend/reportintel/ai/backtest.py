"""Runs a customer's settings over the platform's recorded snapshots. A signal in one snapshot is filled at the NEXT one, with costs,
because nobody can trade at a price that produced the signal."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from ..trading.exits import State, decide
from ..trading.settings import TradingSettings

FEE_PCT = 0.35  # pool and network fees per side


@dataclass(frozen=True)
class Bar:
    ts: float
    price: float
    liquidity: float | None
    market_cap: float | None
    volume_1h: float | None
    score: float | None


def _cost(size_usd: float, liquidity: float | None) -> float:
    """Fees plus price impact in a constant-product pool. Half of the liquidity is on the other side."""
    pool = max((liquidity or 0) / 2, 1)
    return FEE_PCT / 100 + size_usd / (pool + size_usd)


def run(series: dict[str, Sequence[Bar]], t: TradingSettings, sol_usd: float) -> dict[str, Any]:
    size = t.max_trade_sol * sol_usd
    trades: list[dict[str, Any]] = []
    for mint, bars in series.items():
        i = 0
        while i < len(bars) - 1:
            b = bars[i]
            if not (
                b.score is not None
                and b.score >= t.min_score
                and (b.liquidity or 0) >= t.min_liquidity
                and (b.market_cap or 0) >= t.min_market_cap
                and (b.volume_1h or 0) >= t.min_volume_1h
                and mint not in t.excluded
            ):
                i += 1
                continue
            entry = bars[i + 1]
            cost, tokens = size, size * (1 - _cost(size, entry.liquidity)) / entry.price
            got, peak, done, reason, j = 0.0, 0.0, [], "end of the data", i + 1
            while tokens > 0 and j < len(bars):
                now_, last = bars[j], j == len(bars) - 1
                worth = tokens * now_.price
                left = cost * tokens * entry.price / (size * (1 - _cost(size, entry.liquidity)))
                gain = 100 * (worth * (1 - _cost(worth, now_.liquidity)) / left - 1)
                peak = max(peak, gain)
                x = decide(
                    t.exits,
                    State(
                        gain_pct=gain,
                        peak_gain_pct=peak,
                        held_min=(now_.ts - entry.ts) / 60,
                        done_steps=tuple(done),
                        score=now_.score,
                        liquidity=now_.liquidity,
                        entry_liquidity=entry.liquidity,
                    ),
                )
                if x or last:
                    fill = bars[min(j + 1, len(bars) - 1)]
                    part = tokens * (x.sell_pct / 100 if x else 1)
                    got += part * fill.price * (1 - _cost(part * fill.price, fill.liquidity))
                    tokens = 0 if part >= tokens * 0.999 else tokens - part
                    if x:
                        reason = x.reason
                        if x.step is not None:
                            done.append(x.step)
                j += 1
            trades.append(
                {"mint": mint, "entry": entry.ts, "exit": bars[min(j, len(bars) - 1)].ts, "return_pct": 100 * (got / cost - 1), "reason": reason}
            )
            i = max(j, i + 1)
    trades.sort(key=lambda x: x["exit"])
    rs = [x["return_pct"] for x in trades]
    equity, top, drawdown, curve = 0.0, 0.0, 0.0, []
    for x in trades:
        equity += t.max_trade_sol * x["return_pct"] / 100
        top = max(top, equity)
        drawdown = max(drawdown, top - equity)
        curve.append([x["exit"], round(equity, 6)])
    wins, losses = sum(r for r in rs if r > 0), -sum(r for r in rs if r < 0)
    return {
        "trades": len(rs),
        "win_rate": sum(r > 0 for r in rs) / len(rs) if rs else None,
        "average_pct": sum(rs) / len(rs) if rs else None,
        "best_pct": max(rs, default=None),
        "worst_pct": min(rs, default=None),
        "profit_factor": wins / losses if losses else None,
        "result_sol": round(equity, 6),
        "max_drawdown_sol": round(drawdown, 6),
        "curve": curve,
        "last": trades[-50:],
        "tokens": len(series),
        "reliable": len(rs) >= 100,
        "note": "Past results on recorded snapshots, costs estimated. "
        + ("" if len(rs) >= 100 else f"{len(rs)} trades are too few for a conclusion. ")
        + "This says nothing certain about the future.",
    }
