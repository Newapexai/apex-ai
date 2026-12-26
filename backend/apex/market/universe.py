"""Static reference data: which assets are known before any provider answers. Names only, never prices."""

CRYPTO: dict[str, tuple[str, str]] = {
    "bitcoin": ("BTC", "Bitcoin"), "ethereum": ("ETH", "Ethereum"), "solana": ("SOL", "Solana"),
    "ripple": ("XRP", "XRP"), "binancecoin": ("BNB", "BNB"), "cardano": ("ADA", "Cardano"),
    "dogecoin": ("DOGE", "Dogecoin"), "tron": ("TRX", "TRON"), "avalanche-2": ("AVAX", "Avalanche"),
    "chainlink": ("LINK", "Chainlink"), "polkadot": ("DOT", "Polkadot"), "litecoin": ("LTC", "Litecoin"),
    "bitcoin-cash": ("BCH", "Bitcoin Cash"), "stellar": ("XLM", "Stellar"), "sui": ("SUI", "Sui"),
    "hedera-hashgraph": ("HBAR", "Hedera"), "the-open-network": ("TON", "Toncoin"), "near": ("NEAR", "NEAR Protocol"),
    "uniswap": ("UNI", "Uniswap"), "aptos": ("APT", "Aptos"), "internet-computer": ("ICP", "Internet Computer"),
    "ethereum-classic": ("ETC", "Ethereum Classic"), "aave": ("AAVE", "Aave"), "render-token": ("RENDER", "Render"),
    "cosmos": ("ATOM", "Cosmos Hub"), "algorand": ("ALGO", "Algorand"), "vechain": ("VET", "VeChain"),
    "filecoin": ("FIL", "Filecoin"), "arbitrum": ("ARB", "Arbitrum"), "optimism": ("OP", "Optimism"),
    "injective-protocol": ("INJ", "Injective"), "maker": ("MKR", "Maker"), "the-graph": ("GRT", "The Graph"),
    "lido-dao": ("LDO", "Lido DAO"), "celestia": ("TIA", "Celestia"), "monero": ("XMR", "Monero"),
    "hyperliquid": ("HYPE", "Hyperliquid"), "ondo-finance": ("ONDO", "Ondo"), "jupiter-exchange-solana": ("JUP", "Jupiter"),
    "fetch-ai": ("FET", "Artificial Superintelligence Alliance"), "bittensor": ("TAO", "Bittensor"),
    "shiba-inu": ("SHIB", "Shiba Inu"), "pepe": ("PEPE", "Pepe"), "bonk": ("BONK", "Bonk"),
    "dogwifcoin": ("WIF", "dogwifhat"), "floki": ("FLOKI", "FLOKI"), "pudgy-penguins": ("PENGU", "Pudgy Penguins"),
    "official-trump": ("TRUMP", "Official Trump"), "fartcoin": ("FARTCOIN", "Fartcoin"), "brett": ("BRETT", "Brett"),
    "popcat": ("POPCAT", "Popcat"), "mog-coin": ("MOG", "Mog Coin"), "book-of-meme": ("BOME", "BOOK OF MEME"),
    "tether": ("USDT", "Tether"), "usd-coin": ("USDC", "USDC"), "dai": ("DAI", "Dai"),
}
MEMES = {"dogecoin", "shiba-inu", "pepe", "bonk", "dogwifcoin", "floki", "pudgy-penguins", "official-trump",
         "fartcoin", "brett", "popcat", "mog-coin", "book-of-meme"}
STABLECOINS = {"USDT", "USDC", "DAI", "USDS", "USDE", "FDUSD", "TUSD", "PYUSD", "USD1", "USDD", "BUIDL", "USDTB"}
SYMBOL_TO_COIN = {symbol: coin for coin, (symbol, _) in CRYPTO.items()}

STOCKS: dict[str, tuple[str, str]] = {
    "AAPL": ("Apple", "Technology"), "MSFT": ("Microsoft", "Technology"), "NVDA": ("NVIDIA", "Technology"),
    "GOOGL": ("Alphabet Class A", "Technology"), "AMZN": ("Amazon", "Consumer Discretionary"),
    "META": ("Meta Platforms", "Technology"), "TSLA": ("Tesla", "Consumer Discretionary"),
    "AVGO": ("Broadcom", "Technology"), "BRK.B": ("Berkshire Hathaway B", "Finance"), "JPM": ("JPMorgan Chase", "Finance"),
    "LLY": ("Eli Lilly", "Health Care"), "V": ("Visa", "Finance"), "MA": ("Mastercard", "Finance"),
    "UNH": ("UnitedHealth", "Health Care"), "XOM": ("Exxon Mobil", "Energy"), "COST": ("Costco", "Consumer Staples"),
    "WMT": ("Walmart", "Consumer Staples"), "PG": ("Procter & Gamble", "Consumer Staples"),
    "HD": ("Home Depot", "Consumer Discretionary"), "JNJ": ("Johnson & Johnson", "Health Care"),
    "NFLX": ("Netflix", "Consumer Discretionary"), "ORCL": ("Oracle", "Technology"), "CRM": ("Salesforce", "Technology"),
    "AMD": ("Advanced Micro Devices", "Technology"), "BAC": ("Bank of America", "Finance"),
    "KO": ("Coca-Cola", "Consumer Staples"), "PEP": ("PepsiCo", "Consumer Staples"), "CVX": ("Chevron", "Energy"),
    "MRK": ("Merck", "Health Care"), "ABBV": ("AbbVie", "Health Care"), "ADBE": ("Adobe", "Technology"),
    "INTC": ("Intel", "Technology"), "QCOM": ("Qualcomm", "Technology"), "CSCO": ("Cisco", "Technology"),
    "PLTR": ("Palantir", "Technology"), "UBER": ("Uber", "Industrials"), "DIS": ("Walt Disney", "Consumer Discretionary"),
    "NKE": ("Nike", "Consumer Discretionary"), "MCD": ("McDonald's", "Consumer Discretionary"), "BA": ("Boeing", "Industrials"),
    "GE": ("GE Aerospace", "Industrials"), "CAT": ("Caterpillar", "Industrials"), "GS": ("Goldman Sachs", "Finance"),
    "MS": ("Morgan Stanley", "Finance"), "PFE": ("Pfizer", "Health Care"), "TMO": ("Thermo Fisher", "Health Care"),
    "MU": ("Micron", "Technology"), "ARM": ("Arm Holdings", "Technology"), "SMCI": ("Super Micro Computer", "Technology"),
    "COIN": ("Coinbase Global", "Finance"), "MSTR": ("Strategy", "Technology"), "HOOD": ("Robinhood", "Finance"),
    "MARA": ("MARA Holdings", "Finance"), "PYPL": ("PayPal", "Finance"), "SHOP": ("Shopify", "Technology"),
    "SOFI": ("SoFi", "Finance"), "RIVN": ("Rivian", "Consumer Discretionary"), "F": ("Ford", "Consumer Discretionary"),
    "GM": ("General Motors", "Consumer Discretionary"), "T": ("AT&T", "Telecommunications"),
    "IBM": ("IBM", "Technology"), "NOW": ("ServiceNow", "Technology"), "INTU": ("Intuit", "Technology"), "TXN": ("Texas Instruments", "Technology"),
    "AMAT": ("Applied Materials", "Technology"), "PANW": ("Palo Alto Networks", "Technology"), "CRWD": ("CrowdStrike", "Technology"),
    "SNOW": ("Snowflake", "Technology"), "DELL": ("Dell Technologies", "Technology"), "WFC": ("Wells Fargo", "Finance"),
    "C": ("Citigroup", "Finance"), "AXP": ("American Express", "Finance"), "BLK": ("BlackRock", "Finance"), "SCHW": ("Charles Schwab", "Finance"),
    "LOW": ("Lowe's", "Consumer Discretionary"), "SBUX": ("Starbucks", "Consumer Discretionary"), "TGT": ("Target", "Consumer Staples"),
    "BKNG": ("Booking Holdings", "Consumer Discretionary"), "ABNB": ("Airbnb", "Consumer Discretionary"), "PM": ("Philip Morris", "Consumer Staples"),
    "MDLZ": ("Mondelez", "Consumer Staples"), "CMCSA": ("Comcast", "Telecommunications"), "TMUS": ("T-Mobile US", "Telecommunications"),
    "VZ": ("Verizon", "Telecommunications"), "LIN": ("Linde", "Materials"), "NEE": ("NextEra Energy", "Utilities"),
    "COP": ("ConocoPhillips", "Energy"), "RTX": ("RTX", "Industrials"), "LMT": ("Lockheed Martin", "Industrials"),
    "HON": ("Honeywell", "Industrials"), "UPS": ("UPS", "Industrials"), "DE": ("Deere", "Industrials"), "UNP": ("Union Pacific", "Industrials"),
    "AMGN": ("Amgen", "Health Care"), "GILD": ("Gilead Sciences", "Health Care"), "ISRG": ("Intuitive Surgical", "Health Care"),
    "ABT": ("Abbott", "Health Care"), "DHR": ("Danaher", "Health Care"), "BMY": ("Bristol Myers Squibb", "Health Care"),
    "CVS": ("CVS Health", "Health Care"),
}
ETFS: dict[str, str] = {
    "SPY": "SPDR S&P 500", "QQQ": "Invesco QQQ (Nasdaq 100)", "DIA": "SPDR Dow Jones", "IWM": "iShares Russell 2000",
    "VTI": "Vanguard Total Market", "VOO": "Vanguard S&P 500", "GLD": "SPDR Gold", "SLV": "iShares Silver",
    "TLT": "iShares 20+ Year Treasury", "XLK": "Technology Select Sector", "XLF": "Financial Select Sector",
    "XLE": "Energy Select Sector", "XLV": "Health Care Select Sector", "SMH": "VanEck Semiconductor",
    "ARKK": "ARK Innovation", "IBIT": "iShares Bitcoin Trust", "ETHA": "iShares Ethereum Trust", "USO": "United States Oil",
}
INDICES: dict[str, str] = {"^GSPC": "S&P 500", "^IXIC": "Nasdaq Composite", "^DJI": "Dow Jones", "^RUT": "Russell 2000",
                           "^VIX": "VIX volatility"}

SCAN_CRYPTO = [c for c, (s, _) in CRYPTO.items() if s not in STABLECOINS]
# The funds come first, because the dashboard uses them too.
SCAN_STOCKS = [f"etf:{s}" for s in ("SPY", "QQQ", "GLD", "DIA", "IWM", "TLT", "SMH", "IBIT")] + [f"stock:{s}" for s in STOCKS]
