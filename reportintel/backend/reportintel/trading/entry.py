"""Decides whether a token fits a customer's settings. Pure functions."""

from dataclasses import dataclass

from ..ai.features import buy_share
from ..market.safety import Safety, unproven
from ..providers.models import TokenMarket
from ..providers.rpc import LAMPORTS
from .settings import TradingSettings

RESERVE = 10_000_000  # 0.01 SOL stay in the wallet for fees, otherwise nothing could be sold any more
MIN_TRADE = 5_000_000


@dataclass(frozen=True)
class Budget:
    balance: int
    spent_24h: int
    exposure: int
    open_positions: int
    plan_positions: int


def refusals(t: TradingSettings, m: TokenMarket, safety: Safety | None, score: float | None, p_up: float | None) -> list[str]:
    """All reasons against a purchase. A figure that is unknown counts as not fulfilled."""
    no: list[str] = []

    def least(name: str, value: float | None, minimum: float, money: bool = True) -> None:
        if minimum > 0 and (value is None or value < minimum):
            shown = "unknown" if value is None else f"${value:,.0f}" if money else f"{value:g}"
            no.append(f"{name} is {shown}, minimum {f'${minimum:,.0f}' if money else f'{minimum:g}'}")

    if m.mint in t.excluded:
        no.append("the token is on your exclusion list")
    least("Liquidity", m.liquidity, t.min_liquidity)
    least("Market capitalisation", m.market_cap, t.min_market_cap)
    least("Hourly volume", m.volume_1h, t.min_volume_1h)
    least("AI score", score, t.min_score, money=False)
    if safety is None:
        no.append("there is no security report")
    else:
        if safety.blockers:
            no.append(safety.blockers[0].rstrip("."))
        if safety.risk > t.max_risk:
            no.append(f"risk is {safety.risk}, maximum {t.max_risk}")
        if unproven(safety.checks):
            no.append("an essential security check has no result")
    age = m.age_minutes
    if age is None or age < t.min_age_min:
        no.append(f"age is {'unknown' if age is None else f'{age:.0f} minutes'}, minimum {t.min_age_min}")
    elif t.max_age_min is not None and age > t.max_age_min:
        no.append(f"the token is older than {t.max_age_min} minutes")
    if t.min_p_up and (p_up is None or 100 * p_up < t.min_p_up):
        no.append(f"probability of a rise is {'unknown' if p_up is None else f'{p_up:.0%}'}, minimum {t.min_p_up:g}%")
    share = buy_share(m)
    if t.min_buy_share and (share is None or 100 * share < t.min_buy_share):
        no.append(f"share of buyers is {'unknown' if share is None else f'{share:.0%}'}, minimum {t.min_buy_share:g}%")
    if t.max_change_1h is not None and (m.change_1h is None or m.change_1h > t.max_change_1h):
        no.append(f"the price already moved {'by an unknown amount' if m.change_1h is None else f'{m.change_1h:+.0f}%'} within an hour")
    if m.promoted and not t.allow_promoted:
        no.append("somebody pays to advertise this token")
    return no


def size(t: TradingSettings, b: Budget, platform_max_sol: float, wanted: int | None = None) -> tuple[int, str | None]:
    """Lamports to spend, or 0 with the reason."""
    if b.open_positions >= min(t.max_positions, b.plan_positions):
        return 0, "the maximum number of open positions is reached"

    def lam(x: float) -> int:
        return int(round(x * LAMPORTS))

    limits = [
        (min(lam(t.max_trade_sol), lam(platform_max_sol)), "the maximum per trade"),
        (lam(t.max_daily_sol) - b.spent_24h, "the daily maximum"),
        (lam(t.max_exposure_sol) - b.exposure, "the maximum exposure"),
        (b.balance - RESERVE, "the balance of the trading wallet (0.01 SOL are kept for fees)"),
    ]
    most, why = min(limits, key=lambda x: x[0])
    if wanted is not None:
        return (
            (wanted, None)
            if MIN_TRADE <= wanted <= most
            else (
                0,
                f"{wanted / LAMPORTS:g} SOL is above {why}: at most {max(most, 0) / LAMPORTS:.4g} SOL"
                if wanted > most
                else "the minimum is 0.005 SOL",
            )
        )
    return (most, None) if most >= MIN_TRADE else (0, f"{why} leaves only {max(most, 0) / LAMPORTS:.4g} SOL")
