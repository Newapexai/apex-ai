"""Default news feeds, topic rules and asset names. All rules are visible to the user as the reason for a label."""

FEEDS: list[dict[str, str]] = [
    {"name": "CoinDesk", "url": "https://www.coindesk.com/arc/outboundfeeds/rss/", "category": "crypto"},
    {"name": "Cointelegraph", "url": "https://cointelegraph.com/rss", "category": "crypto"},
    {"name": "Decrypt", "url": "https://decrypt.co/feed", "category": "crypto"},
    {"name": "Bitcoin Magazine", "url": "https://bitcoinmagazine.com/feed", "category": "crypto"},
    {"name": "WSJ Markets", "url": "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain", "category": "stocks"},
    {"name": "MarketWatch", "url": "https://feeds.content.dowjones.io/public/rss/mw_topstories", "category": "stocks"},
    {"name": "Yahoo Finance", "url": "https://finance.yahoo.com/news/rssindex", "category": "stocks"},
    {"name": "Investing.com", "url": "https://www.investing.com/rss/news_25.rss", "category": "stocks"},
    {"name": "Federal Reserve", "url": "https://www.federalreserve.gov/feeds/press_all.xml", "category": "economy"},
    {"name": "European Central Bank", "url": "https://www.ecb.europa.eu/rss/press.html", "category": "economy"},
    {"name": "SEC", "url": "https://www.sec.gov/news/pressreleases.rss", "category": "economy"},
    {"name": "GlobeNewswire", "url": "https://www.globenewswire.com/RssFeed/subjectcode/13-Earnings%20Releases%20And%20Operating%20Results/feedTitle/earnings",
     "category": "companies"},
]

# topic: (label, relevance, words)
TOPICS: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "security": ("Hack or exploit", "high", ("hack", "hacked", "exploit", "exploited", "drained", "drains", "stolen", "breach", "rug pull")),
    "rates": ("Interest rates", "high", ("interest rate", "interest rates", "rate cut", "rate hike", "fomc", "federal reserve", "ecb",
                                         "monetary policy", "powell")),
    "inflation": ("Inflation and jobs data", "high", ("inflation", "cpi", "ppi", "payrolls", "jobs report", "unemployment", "gdp", "recession")),
    "regulation": ("Regulation or lawsuit", "high", ("sec", "cftc", "regulator", "regulation", "lawsuit", "sues", "sued", "ban", "banned",
                                                     "indicted", "charged", "settlement", "antitrust", "legislation", "senate", "congress")),
    "etf": ("Funds and ETFs", "medium", ("etf", "etfs", "fund flows", "inflows", "outflows", "blackrock", "grayscale")),
    "earnings": ("Company results", "medium", ("earnings", "quarterly", "revenue", "guidance", "profit", "results", "eps")),
    "deal": ("Merger or deal", "medium", ("acquire", "acquires", "acquisition", "merger", "takeover", "buyout", "stake", "ipo")),
    "capital": ("Buyback or dividend", "medium", ("buyback", "buy back", "dividend", "stock split")),
    "listing": ("Listing or launch", "medium", ("listing", "listed", "lists", "launch", "launches", "mainnet", "upgrade", "airdrop", "token unlock")),
    "price": ("Large price move", "low", ("surges", "soars", "jumps", "plunges", "crashes", "tumbles", "rallies", "slumps", "record high",
                                          "all-time high")),
}

# Names that identify an asset on their own. Short tickers need a "$", or capitals next to a market word.
ALIASES: dict[str, tuple[str, ...]] = {
    "crypto:bitcoin": ("bitcoin", "btc"), "crypto:ethereum": ("ethereum", "ether", "eth"), "crypto:solana": ("solana",),
    "crypto:ripple": ("xrp", "ripple"), "crypto:binancecoin": ("bnb", "binance coin"), "crypto:cardano": ("cardano",),
    "crypto:dogecoin": ("dogecoin", "doge"), "crypto:tron": ("tron network", "trx"), "crypto:avalanche-2": ("avax",),
    "crypto:chainlink": ("chainlink",), "crypto:polkadot": ("polkadot",), "crypto:litecoin": ("litecoin", "ltc"),
    "crypto:shiba-inu": ("shiba inu", "shib"), "crypto:pepe": ("pepe coin", "pepecoin"), "crypto:sui": ("sui network",),
    "crypto:tether": ("tether", "usdt"), "crypto:usd-coin": ("usdc",), "crypto:uniswap": ("uniswap",), "crypto:aave": ("aave",),
    "crypto:monero": ("monero", "xmr"), "crypto:stellar": ("stellar lumens", "xlm"), "crypto:hyperliquid": ("hyperliquid",),
    "stock:AAPL": ("apple",), "stock:MSFT": ("microsoft",), "stock:NVDA": ("nvidia",), "stock:GOOGL": ("alphabet", "google"),
    "stock:AMZN": ("amazon",), "stock:META": ("meta platforms", "facebook"), "stock:TSLA": ("tesla",), "stock:AVGO": ("broadcom",),
    "stock:NFLX": ("netflix",), "stock:AMD": ("advanced micro devices", "amd"), "stock:INTC": ("intel",), "stock:JPM": ("jpmorgan",),
    "stock:BAC": ("bank of america",), "stock:GS": ("goldman sachs",), "stock:MS": ("morgan stanley",), "stock:WMT": ("walmart",),
    "stock:COIN": ("coinbase",), "stock:MSTR": ("microstrategy",), "stock:HOOD": ("robinhood",), "stock:PLTR": ("palantir",),
    "stock:BA": ("boeing",), "stock:DIS": ("disney",), "stock:XOM": ("exxon",), "stock:PFE": ("pfizer",), "stock:LLY": ("eli lilly",),
    "stock:UNH": ("unitedhealth",), "stock:ORCL": ("oracle corp", "oracle shares"), "stock:MU": ("micron",), "stock:NKE": ("nike",),
    "stock:PYPL": ("paypal",), "stock:BRK.B": ("berkshire",), "stock:KO": ("coca-cola",), "stock:COST": ("costco",),
    "index:^GSPC": ("s&p 500",), "index:^IXIC": ("nasdaq composite", "nasdaq"), "index:^DJI": ("dow jones", "dow industrials"),
    "index:^VIX": ("vix",), "etf:GLD": ("gold price", "gold prices"),
}
# Tickers that are also everyday words count only when written "$LINK" or "LINK token".
MARKET_WORDS = r"(?:token|coin|price|shares|stock|rally|rallies|holders|traders|network)"
