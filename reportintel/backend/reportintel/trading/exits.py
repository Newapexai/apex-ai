"""Decides whether an open position should be sold. Pure functions: no clock, no network, no database."""

from dataclasses import dataclass

from .settings import ExitRules


@dataclass(frozen=True)
class State:
    gain_pct: float  # from the price a sale would bring now, against the average cost
    peak_gain_pct: float
    held_min: float
    done_steps: tuple[int, ...] = ()
    score: float | None = None
    liquidity: float | None = None
    entry_liquidity: float | None = None
    blockers: tuple[str, ...] = ()


@dataclass(frozen=True)
class Exit:
    sell_pct: float
    reason: str
    step: int | None = None
    urgent: bool = False  # protective: may use the full slippage limit


def decide(rules: ExitRules, s: State) -> Exit | None:
    """Protection first, then profit, then time."""
    if rules.exit_on_danger and s.blockers:
        return Exit(100, f"Security warning: {s.blockers[0]}", urgent=True)
    if rules.liquidity_drop_pct and s.liquidity is not None and s.entry_liquidity:
        drop = 100 * (1 - s.liquidity / s.entry_liquidity)
        if drop >= rules.liquidity_drop_pct:
            return Exit(100, f"Liquidity fell by {drop:.0f}% since the purchase", urgent=True)
    if rules.stop_loss_pct is not None and s.gain_pct <= -rules.stop_loss_pct:
        return Exit(100, f"Stop-loss at {s.gain_pct:.1f}%", urgent=True)
    if rules.trailing_pct is not None and s.peak_gain_pct >= rules.trailing_start_pct:
        # Distance measured on the value, not on the percentage points: 100% gain falling to 60% is a loss of 20%.
        fall = 100 * (1 - (100 + s.gain_pct) / (100 + s.peak_gain_pct))
        if fall >= rules.trailing_pct:
            return Exit(100, f"Trailing exit, {fall:.1f}% below the peak", urgent=True)
    open_steps = [(i, st) for i, st in enumerate(rules.take_profit) if i not in s.done_steps]
    reached = [(i, st) for i, st in open_steps if s.gain_pct >= st.gain_pct]
    if reached:
        i, st = reached[0]
        return Exit(st.sell_pct, f"Take-profit {st.gain_pct:g}% reached at {s.gain_pct:.1f}%", step=i)
    if rules.ai_exit_below is not None and s.score is not None and s.score < rules.ai_exit_below:
        return Exit(100, f"AI score fell to {s.score:.0f}")
    if rules.max_hold_min is not None and s.held_min >= rules.max_hold_min:
        return Exit(100, f"Held for {s.held_min / 60:.1f} hours")
    return None
