from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Plan

# What the code can switch on or off. Administrators combine these per plan.
FEATURES = {
    "scanner": "Market scanner",
    "trending": "Trending tokens",
    "analysis": "AI token analysis",
    "alerts": "Notifications",
    "watchlist": "Watchlists",
    "portfolio": "Portfolio monitoring",
    "advanced_analysis": "Probabilities, scenarios and the full security report",
    "custom_alerts": "Custom alert rules",
    "filters": "Advanced token filters",
    "auto_trading": "Authorised automated trading",
    "positions": "Position monitoring",
    "portfolio_analytics": "Portfolio analytics",
    "advanced_trading": "Exit ladders, AI exits and custom entry conditions",
    "backtest": "Strategy backtests on recorded data",
    "reports": "Trade reports as CSV",
    "priority": "Orders are processed first",
}
STARTER = ["scanner", "trending", "analysis", "alerts", "watchlist", "portfolio"]
PRO = STARTER + ["advanced_analysis", "custom_alerts", "filters", "auto_trading", "positions", "portfolio_analytics"]
ELITE = PRO + ["advanced_trading", "backtest", "reports", "priority"]

DEFAULTS = [
    Plan(
        code="STARTER",
        name="Starter",
        price_cents=999,
        rank=1,
        features=STARTER,
        limits={"scan_rows": 15, "watchlist": 15, "alert_rules": 0, "max_positions": 0},
    ),
    Plan(
        code="PRO",
        name="Pro",
        price_cents=2499,
        rank=2,
        features=PRO,
        limits={"scan_rows": 40, "watchlist": 60, "alert_rules": 25, "max_positions": 5},
    ),
    Plan(
        code="ELITE",
        name="Elite",
        price_cents=4999,
        rank=3,
        features=ELITE,
        limits={"scan_rows": 100, "watchlist": 250, "alert_rules": 100, "max_positions": 15},
    ),
]


async def ensure_plans(s: AsyncSession) -> None:
    """Adds missing plans. Never overwrites what an administrator changed."""
    have = set((await s.execute(select(Plan.code))).scalars())
    for p in DEFAULTS:
        if p.code not in have:
            s.add(
                Plan(
                    code=p.code,
                    name=p.name,
                    price_cents=p.price_cents,
                    rank=p.rank,
                    features=list(p.features),
                    limits=dict(p.limits),
                    description=[],
                    currency="EUR",
                    period_days=30,
                    active=True,
                )
            )


async def active_plans(s: AsyncSession) -> list[Plan]:
    return list((await s.execute(select(Plan).where(Plan.active).order_by(Plan.rank))).scalars())
