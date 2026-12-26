"""Solana JSON-RPC over several endpoints. The next one is asked when one fails; an answer with an error is an answer."""

import time
from typing import Any

from ..errors import AppError, Unavailable
from .http import ProviderClient


class RpcError(AppError):
    def __init__(self, error: dict[str, Any]):
        super().__init__(f"Solana refused the request: {str(error.get('message'))[:200]}")
        self.code, self.data = error.get("code"), error.get("data") or {}


# Codes that describe the state of one node, not of the request: behind, unhealthy, rate limited.
_NODE_TROUBLE = {-32004, -32005, -32014, -32016, 429, -32429}
CLOSED_FOR_S = 1800


def _not_offered(e: RpcError) -> bool:
    """Free endpoints switch off expensive methods, some with the code for wrong parameters. Another endpoint may offer them."""
    text = e.message.lower()
    return e.code == -32601 or any(x in text for x in ("request blocked", "method not", "not available", "not supported on", "upgrade your plan"))


class SolanaRpc:
    def __init__(self, urls: list[str], transport: Any = None, per_second: float = 8):
        # The full address is passed with every call: as a base address, httpx would put a slash behind an "?api-key=".
        self.closed: dict[tuple[str, str], float] = {}  # which endpoint does not offer which method
        self.clients = [(ProviderClient(f"solana-rpc-{i + 1}", "", per_second, transport=transport, timeout=20), u) for i, u in enumerate(urls)]

    async def call(self, method: str, *params: Any) -> Any:
        last: Exception = Unavailable("No Solana RPC endpoint is configured.")
        for c, url in self.clients:
            if self.closed.get((c.name, method), 0) > time.monotonic():
                last = Unavailable(f"{c.name} does not offer {method}.") if isinstance(last, Unavailable) else last
                continue
            try:
                data = await c.request("POST", url, body={"jsonrpc": "2.0", "id": 1, "method": method, "params": list(params)}, tries=2)
            except Unavailable as e:
                last = e
                continue
            if data.get("error"):
                last = RpcError(data["error"])
                if _not_offered(last):
                    self.closed[c.name, method] = time.monotonic() + CLOSED_FOR_S
                    last = Unavailable(f"{c.name} does not offer {method}.")
                    continue
                if last.code in _NODE_TROUBLE:
                    continue
                raise last
            return data.get("result")
        raise last

    async def balance(self, address: str) -> int:
        return int((await self.call("getBalance", address, {"commitment": "confirmed"}))["value"])

    async def token_accounts(self, owner: str) -> list[dict[str, Any]]:
        """All SPL and Token-2022 balances of a wallet."""
        out = []
        for program in (TOKEN_PROGRAM, TOKEN_2022):
            r = await self.call("getTokenAccountsByOwner", owner, {"programId": program}, {"encoding": "jsonParsed", "commitment": "confirmed"})
            for a in r["value"]:
                info = a["account"]["data"]["parsed"]["info"]
                amount = info["tokenAmount"]
                out.append(
                    {
                        "account": a["pubkey"],
                        "mint": info["mint"],
                        "raw": int(amount["amount"]),
                        "decimals": int(amount["decimals"]),
                        "program": program,
                    }
                )
        return out

    async def token_balance(self, owner: str, mint: str) -> int:
        r = await self.call("getTokenAccountsByOwner", owner, {"mint": mint}, {"encoding": "jsonParsed", "commitment": "confirmed"})
        return sum(int(a["account"]["data"]["parsed"]["info"]["tokenAmount"]["amount"]) for a in r["value"])

    async def account(self, address: str) -> dict[str, Any] | None:
        return (await self.call("getAccountInfo", address, {"encoding": "jsonParsed", "commitment": "confirmed"}))["value"]

    async def accounts(self, addresses: list[str]) -> list[dict[str, Any] | None]:
        out: list[dict[str, Any] | None] = []
        for i in range(0, len(addresses), 100):
            out += (await self.call("getMultipleAccounts", addresses[i : i + 100], {"encoding": "jsonParsed", "commitment": "confirmed"}))["value"]
        return out

    async def largest_accounts(self, mint: str) -> list[dict[str, Any]]:
        return (await self.call("getTokenLargestAccounts", mint, {"commitment": "confirmed"}))["value"]

    async def latest_blockhash(self) -> tuple[str, int]:
        v = (await self.call("getLatestBlockhash", {"commitment": "confirmed"}))["value"]
        return v["blockhash"], int(v["lastValidBlockHeight"])

    async def block_height(self) -> int:
        return int(await self.call("getBlockHeight", {"commitment": "confirmed"}))

    async def simulate(self, tx_b64: str, watch: list[str], verify: bool = False) -> dict[str, Any]:
        return (
            await self.call(
                "simulateTransaction",
                tx_b64,
                {
                    "encoding": "base64",
                    "commitment": "confirmed",
                    "sigVerify": verify,
                    "replaceRecentBlockhash": not verify,
                    "accounts": {"encoding": "base64", "addresses": watch},
                },
            )
        )["value"]

    async def send(self, tx_b64: str) -> str:
        return await self.call("sendTransaction", tx_b64, {"encoding": "base64", "skipPreflight": True, "maxRetries": 0})

    async def status(self, signature: str) -> dict[str, Any] | None:
        return (await self.call("getSignatureStatuses", [signature], {"searchTransactionHistory": True}))["value"][0]

    async def transaction(self, signature: str) -> dict[str, Any] | None:
        return await self.call(
            "getTransaction", signature, {"encoding": "jsonParsed", "commitment": "confirmed", "maxSupportedTransactionVersion": 1}
        )

    async def signatures(self, address: str, limit: int = 25) -> list[dict[str, Any]]:
        return await self.call("getSignaturesForAddress", address, {"limit": limit, "commitment": "confirmed"})

    async def close(self) -> None:
        for c, _ in self.clients:
            await c.close()


TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022 = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
WSOL = "So11111111111111111111111111111111111111112"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
LAMPORTS = 1_000_000_000
