"""What a customer allows the engine to do. The limits here are the customer's; the platform ceiling and the signed mandate lie above."""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Pct = Annotated[float, Field(ge=0, le=100)]


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gain_pct: float = Field(gt=0, le=100_000)
    sell_pct: float = Field(gt=0, le=100)  # of what is left at that moment


class ExitRules(BaseModel):
    model_config = ConfigDict(extra="forbid")
    take_profit: list[Step] = Field(default_factory=lambda: [Step(gain_pct=40, sell_pct=100)], max_length=6)
    stop_loss_pct: float | None = Field(20, ge=1, le=95)
    trailing_pct: float | None = Field(None, ge=1, le=90)  # distance from the peak
    trailing_start_pct: float = Field(15, ge=0, le=10_000)  # gain from which trailing begins
    max_hold_min: int | None = Field(None, ge=5, le=43_200)
    ai_exit_below: float | None = Field(None, ge=0, le=100)
    liquidity_drop_pct: float | None = Field(40, ge=5, le=95)
    exit_on_danger: bool = True

    @model_validator(mode="after")
    def _steps_rise(self) -> "ExitRules":
        gains = [s.gain_pct for s in self.take_profit]
        if gains != sorted(set(gains)):
            raise ValueError("The gains of the take-profit steps must rise.")
        return self


class TradingSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_trade_sol: float = Field(0.05, ge=0.005, le=1000)
    max_daily_sol: float = Field(0.15, ge=0.005, le=10_000)
    max_exposure_sol: float = Field(0.25, ge=0.005, le=10_000)
    max_positions: int = Field(2, ge=1, le=50)
    min_liquidity: float = Field(60_000, ge=5_000)
    min_market_cap: float = Field(250_000, ge=0)
    min_volume_1h: float = Field(20_000, ge=0)
    max_slippage_bps: int = Field(150, ge=10, le=3_000)
    max_price_impact_pct: float = Field(2, ge=0.1, le=25)
    max_priority_lamports: int = Field(1_000_000, ge=0, le=20_000_000)
    min_score: float = Field(80, ge=50, le=100)
    max_risk: int = Field(30, ge=0, le=84)
    min_age_min: int = Field(360, ge=0)
    max_age_min: int | None = Field(None, ge=1)
    excluded: list[Annotated[str, Field(min_length=32, max_length=44)]] = Field(default_factory=list, max_length=200)
    # Entry conditions
    min_p_up: Pct = 0
    min_buy_share: Pct = 50
    max_change_1h: float | None = Field(60, ge=1)  # do not run after a price that has already risen
    allow_promoted: bool = False
    exits: ExitRules = Field(default_factory=ExitRules)

    @model_validator(mode="after")
    def _consistent(self) -> "TradingSettings":
        if not self.max_trade_sol <= self.max_daily_sol:
            raise ValueError("The maximum per trade cannot be above the daily maximum.")
        if self.max_trade_sol > self.max_exposure_sol:
            raise ValueError("The maximum per trade cannot be above the maximum exposure.")
        if self.max_age_min is not None and self.max_age_min <= self.min_age_min:
            raise ValueError("The maximum age must be above the minimum age.")
        return self


Preset = Literal["conservative", "balanced", "aggressive"]
PRESETS: dict[str, dict[str, Any]] = {
    "conservative": {},
    "balanced": {
        "max_trade_sol": 0.1,
        "max_daily_sol": 0.4,
        "max_exposure_sol": 0.6,
        "max_positions": 4,
        "min_liquidity": 30_000,
        "min_market_cap": 100_000,
        "min_volume_1h": 10_000,
        "max_slippage_bps": 300,
        "max_price_impact_pct": 3,
        "min_score": 75,
        "max_risk": 45,
        "min_age_min": 60,
        "max_change_1h": 120,
        "exits": {
            "take_profit": [{"gain_pct": 50, "sell_pct": 50}, {"gain_pct": 120, "sell_pct": 100}],
            "stop_loss_pct": 25,
            "trailing_pct": 20,
            "trailing_start_pct": 25,
            "max_hold_min": 1440,
        },
    },
    "aggressive": {
        "max_trade_sol": 0.25,
        "max_daily_sol": 1.5,
        "max_exposure_sol": 2,
        "max_positions": 5,
        "min_liquidity": 15_000,
        "min_market_cap": 40_000,
        "min_volume_1h": 5_000,
        "max_slippage_bps": 700,
        "max_price_impact_pct": 6,
        "min_score": 68,
        "max_risk": 60,
        "min_age_min": 10,
        "max_change_1h": 300,
        "exits": {
            "take_profit": [{"gain_pct": 80, "sell_pct": 40}, {"gain_pct": 200, "sell_pct": 100}],
            "stop_loss_pct": 35,
            "trailing_pct": 30,
            "trailing_start_pct": 40,
            "max_hold_min": 720,
            "liquidity_drop_pct": 50,
        },
    },
}


def preset(name: str) -> TradingSettings:
    return TradingSettings(**PRESETS[name])


def advanced_fields(t: TradingSettings) -> list[str]:
    """Settings that belong to the plan feature 'advanced_trading'."""
    out = []
    if t.min_p_up > 0:
        out.append("minimum probability")
    if t.exits.ai_exit_below is not None:
        out.append("AI exit")
    if len(t.exits.take_profit) > 2:
        out.append("more than two take-profit steps")
    return out
