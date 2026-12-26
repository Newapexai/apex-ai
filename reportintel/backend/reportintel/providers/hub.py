"""The set of providers one process works with."""

from typing import Any

from ..config import settings
from .dex import Birdeye, DexScreener, GeckoTerminal
from .http import ProviderClient
from .jupiter import Jupiter
from .rpc import SolanaRpc


class Hub:
    def __init__(self, transport: Any = None):
        s = settings()
        key = {"x-api-key": s.jupiter_api_key} if s.jupiter_api_key else {}
        # Published limits: Jupiter 5 in 10 seconds without and 10 in 10 seconds with a free key (a little slower here, as a sixth
        # request at the edge of the window is refused), DexScreener 300/min, GeckoTerminal 30/min.
        self.jupiter = Jupiter(ProviderClient("jupiter", s.jupiter_url, 0.92 if key else 0.46, key, transport))
        self.dexscreener = DexScreener(ProviderClient("dexscreener", s.dexscreener_url, 4, None, transport))
        self.gecko = GeckoTerminal(ProviderClient("geckoterminal", s.gecko_url, 0.45, None, transport))
        self.birdeye = (
            Birdeye(ProviderClient("birdeye", s.birdeye_url, 1, {"X-API-KEY": s.birdeye_api_key, "x-chain": "solana"}, transport))
            if s.birdeye_api_key
            else None
        )
        self.rpc = SolanaRpc(s.rpc_list, transport)

    async def close(self) -> None:
        await self.rpc.close()
        for p in (self.jupiter, self.dexscreener, self.gecko, self.birdeye):
            if p:
                await p.client.close()
