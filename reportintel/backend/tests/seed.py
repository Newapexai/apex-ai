"""Invented tokens for the browser test."""

import json
import sys
import urllib.request

TOKENS = [
    {"symbol": "ORBIT", "name": "Orbit cat", "price": 0.0184, "holders": 21_000, "buyers": 1500, "sellers": 500, "v1h": 620_000, "liquidity": 640_000, "mcap": 3_100_000, "change_1h": 34},
    {"symbol": "PEPPER", "name": "Pepper dog", "price": 0.00071, "holders": 8_300, "buyers": 820, "sellers": 610, "v1h": 210_000, "liquidity": 260_000, "mcap": 1_400_000, "change_1h": 11},
    {"symbol": "LUMEN", "name": "Lumen", "price": 1.42, "holders": 44_000, "buyers": 640, "sellers": 700, "v1h": 330_000, "liquidity": 1_900_000, "mcap": 28_000_000, "change_1h": -3},
    {"symbol": "ZIP", "name": "Zip cat", "price": 0.0000042, "holders": 610, "buyers": 210, "sellers": 260, "v1h": 41_000, "liquidity": 33_000, "mcap": 190_000, "change_1h": -18, "age_h": 3},
    {"symbol": "MOSS", "name": "Moss cat", "price": 0.00093, "holders": 1_900, "buyers": 380, "sellers": 240, "v1h": 77_000, "liquidity": 88_000, "mcap": 610_000, "change_1h": 22, "age_h": 9, "boost": True},
    {"symbol": "TRAPX", "name": "Trap", "price": 0.002, "holders": 400, "buyers": 500, "sellers": 90, "v1h": 90_000, "liquidity": 60_000, "mcap": 400_000, "change_1h": 80, "age_h": 2, "freeze": True},
]
for t in TOKENS:
    urllib.request.urlopen(urllib.request.Request(f"{sys.argv[1]}/control/token", json.dumps(t).encode(), method="POST"))  # noqa: S310
