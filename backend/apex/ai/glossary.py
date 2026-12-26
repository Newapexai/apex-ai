"""Plain explanations of the indicators and measures used in the application."""

import re

TERMS: dict[str, tuple[str, str, str]] = {
    # key: (title, what it measures, how to read it and where it fails)
    "rsi": ("Relative Strength Index (RSI)", "Compares the size of recent gains with recent losses over 14 bars, on a scale from 0 to 100.",
            "Above 70 is usually called overbought and below 30 oversold. In a strong trend it can stay there for weeks, so it is a poor signal on its own."),
    "macd": ("MACD", "The gap between a 12-bar and a 26-bar exponential average, with a 9-bar average of that gap as signal line.",
             "A line above its signal shows strengthening momentum. It reacts late and gives many false signals in sideways markets."),
    "ema": ("Exponential moving average (EMA)", "An average price that gives recent bars more weight.",
            "Price above a rising average is commonly read as an uptrend. All averages lag behind the price."),
    "sma": ("Simple moving average (SMA)", "The plain average of the last N closing prices.",
            "The 200-day average is a widely watched dividing line between long-term up and down trends. It lags behind the price."),
    "bollinger": ("Bollinger Bands", "A 20-bar average with bands two standard deviations above and below it.",
                  "Narrow bands mean a quiet market, wide bands a restless one. Touching a band is not a buy or sell signal by itself."),
    "atr": ("Average True Range (ATR)", "The average distance a price travels per bar, including gaps, over 14 bars.",
            "It measures how large moves are, not their direction. Useful for sizing positions and placing stops."),
    "vwap": ("Volume-weighted average price (VWAP)", "The average price paid, weighted by traded volume.",
             "Price above VWAP means the average buyer in the window is in profit. It depends on complete volume data."),
    "obv": ("On-balance volume (OBV)", "Adds volume on rising bars and subtracts it on falling bars.",
            "When price and OBV move apart, the move has less volume behind it. One extreme day can distort it."),
    "volatility": ("Volatility", "How strongly returns vary, scaled to one year.",
                   "Higher means larger swings both ways. It describes the past and can change abruptly."),
    "sharpe": ("Sharpe ratio", "Return per unit of volatility, scaled to one year.",
               "Above 1 is often called good. It needs a long history, and it treats sharp gains and sharp losses the same."),
    "drawdown": ("Drawdown", "The fall from the highest value so far, in percent.",
                 "A 50% drawdown needs a 100% gain to recover. The largest past drawdown is not a limit for the future."),
    "correlation": ("Correlation", "How closely two assets' returns move together, from -1 to 1.",
                    "Near 1 means little diversification. Correlations often rise in a crash, when diversification is needed most."),
    "support": ("Support and resistance", "Price areas where earlier moves turned around.",
                "Estimated here from repeated swing highs and lows. They are zones, not exact lines, and they break."),
    "liquidity": ("Liquidity", "How much can be traded without moving the price.",
                  "Low liquidity means large slippage and, for small tokens, a real chance of not being able to sell."),
    "market cap": ("Market capitalization", "Price times circulating supply.",
                   "It is not the money invested. For illiquid tokens it can be far above what holders could sell for."),
    "fear": ("Fear & greed index", "A 0 to 100 mood score for crypto by alternative.me, from volatility, momentum, social media and other inputs.",
             "Extremes can last long. It describes mood, not value."),
    "slippage": ("Slippage", "The difference between the price you see and the price you get.",
                 "It grows with order size and with low liquidity."),
}
PATTERNS = {
    "rsi": r"\brsi\b|relative strength", "macd": r"\bmacd\b", "ema": r"\bema\b|exponential", "sma": r"\bsma\b|moving averages?",
    "bollinger": r"bollinger", "atr": r"\batr\b|true range", "vwap": r"\bvwap\b", "obv": r"\bobv\b|on.balance", "volatility": r"\bvolatility\b",
    "sharpe": r"\bsharpe\b", "drawdown": r"\bdraw.?downs?\b", "correlation": r"\bcorrelat", "support": r"\bsupport\b|\bresistance\b",
    "liquidity": r"\bliquidity\b", "market cap": r"market cap", "fear": r"fear", "slippage": r"\bslippage\b"}


def find_terms(text: str) -> list[str]:
    return [k for k, p in PATTERNS.items() if re.search(p, text, re.I)]
