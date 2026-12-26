"""The outside world for tests. The blockchain part is real: transactions run in LiteSVM with the real SPL token program, with real
signatures and balances. Only the web APIs around it are imitated. Nothing of this is part of the product."""

import json
import re
from base64 import b64decode, b64encode
from collections import defaultdict
from typing import Any
from urllib.parse import parse_qs

import httpx
from program import elf
from solders.account import Account
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.message import MessageV0
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.system_program import TransferParams, transfer
from solders.transaction import VersionedTransaction
from solders.transaction_metadata import FailedTransactionMetadata

from reportintel.providers.rpc import TOKEN_PROGRAM, WSOL
from reportintel.signer.inspect import JUPITER
from reportintel.trading.chain import ATA_PROGRAM, ata, create_ata

SOL = 1_000_000_000
P = Pubkey.from_string


def token_ix(data: bytes, *accounts: tuple[Any, bool, bool]) -> Instruction:
    return Instruction(P(TOKEN_PROGRAM), data, [AccountMeta(P(str(a)), s, w) for a, s, w in accounts])


def as_json(ix: Instruction) -> dict[str, Any]:
    return {"programId": str(ix.program_id), "data": b64encode(bytes(ix.data)).decode(),
            "accounts": [{"pubkey": str(a.pubkey), "isSigner": a.is_signer, "isWritable": a.is_writable} for a in ix.accounts]}


POOL = str(Pubkey.find_program_address([b"pool"], P(JUPITER))[0])


class Chain:
    def __init__(self) -> None:
        self.svm = LiteSVM().with_sigverify(False).with_blockhash_check(False)
        self.svm.add_program(P(JUPITER), elf())
        self.bank = Keypair()
        self.svm.set_account(self.bank.pubkey(), Account(5_000_000 * SOL, b"", P("11111111111111111111111111111111"), False, 0))
        self.height, self.txs, self.drop, self.down = 1000, {}, False, False
        self.sent: list[str] = []
        self._mint_account(WSOL, 9, None, None, native=True)
        self.run([create_ata(str(self.bank.pubkey()), str(self.bank.pubkey()), WSOL, TOKEN_PROGRAM),
                  transfer(TransferParams(from_pubkey=self.bank.pubkey(), to_pubkey=P(self.vault(WSOL)), lamports=1_000_000 * SOL)),
                  token_ix(b"\x11", (self.vault(WSOL), False, True))])

    def vault(self, mint: str) -> str:
        return ata(str(self.bank.pubkey()), mint)

    def _mint_account(self, mint: str, decimals: int, mint_auth: Pubkey | None, freeze: Pubkey | None, native: bool = False) -> None:
        def opt(k: Pubkey | None) -> bytes:
            return (b"\1\0\0\0" + bytes(k)) if k else bytes(36)
        data = opt(mint_auth) + (0).to_bytes(8, "little") + bytes([decimals, 1]) + opt(freeze)
        self.svm.set_account(P(mint), Account(10_000_000, data, P(TOKEN_PROGRAM), False, 0))

    def run(self, ixs: list[Instruction], *signers: Keypair) -> None:
        pairs = [self.bank, *signers]
        tx = VersionedTransaction(MessageV0.try_compile(self.bank.pubkey(), ixs, [], self.svm.latest_blockhash()), pairs)
        r = self.svm.send_transaction(tx)
        assert not isinstance(r, FailedTransactionMetadata), (r.err(), r.meta().logs())
        self.svm.expire_blockhash()

    def new_token(self, supply: int = 10**15, decimals: int = 6, freeze: bool = False, mintable: bool = False) -> str:
        mint = str(Keypair().pubkey())
        self._mint_account(mint, decimals, self.bank.pubkey(), self.bank.pubkey() if freeze else None)
        me = str(self.bank.pubkey())
        self.run([create_ata(me, me, mint, TOKEN_PROGRAM),
                  token_ix(b"\x07" + supply.to_bytes(8, "little"), (mint, False, True), (self.vault(mint), False, True), (me, True, False))])
        if not mintable:
            self.run([token_ix(b"\x06\0\0", (mint, False, True), (me, True, False))])
        return mint

    def fund(self, address: str, lamports: int) -> None:
        self.run([transfer(TransferParams(from_pubkey=self.bank.pubkey(), to_pubkey=P(address), lamports=lamports))])

    def give(self, address: str, mint: str, amount: int) -> None:
        me = str(self.bank.pubkey())
        self.run([create_ata(me, address, mint, TOKEN_PROGRAM),
                  token_ix(b"\x03" + amount.to_bytes(8, "little"), (self.vault(mint), False, True), (ata(address, mint), False, True), (me, True, False))])

    def approve(self, mint: str, delegate: str, amount: int) -> None:
        self.run([token_ix(b"\x04" + amount.to_bytes(8, "little"), (self.vault(mint), False, True), (delegate, False, False), (self.bank.pubkey(), True, False))])

    def tokens(self, owner: str, mint: str) -> int:
        a = self.svm.get_account(P(ata(owner, mint)))
        return int.from_bytes(bytes(a.data)[64:72], "little") if a and len(a.data) >= 72 else 0

    def lamports(self, address: str) -> int:
        return self.svm.get_balance(P(address)) or 0

    # JSON-RPC

    def _account(self, key: str, encoding: str) -> dict[str, Any] | None:
        a = self.svm.get_account(P(key))
        return self._show(a, encoding) if a and a.lamports else None

    def _show(self, a: Any, encoding: str) -> dict[str, Any]:
        raw, owner = bytes(a.data), str(a.owner)
        out = {"lamports": a.lamports, "owner": owner, "executable": a.executable, "rentEpoch": 0, "space": len(raw)}
        if encoding == "jsonParsed" and owner == TOKEN_PROGRAM and len(raw) == 165:
            mint = str(Pubkey(raw[:32]))
            dec = bytes(self.svm.get_account(P(mint)).data)[44]
            amount = int.from_bytes(raw[64:72], "little")
            owner_ = str(Pubkey(raw[32:64]))
            if owner_ == str(self.bank.pubkey()):
                owner_ = POOL                                  # a real pool belongs to a program, not to somebody's key
            info = {"mint": mint, "owner": owner_, "tokenAmount": {"amount": str(amount), "decimals": dec, "uiAmount": amount / 10**dec}}
            return out | {"data": {"program": "spl-token", "parsed": {"type": "account", "info": info}}}
        if encoding == "jsonParsed" and owner == TOKEN_PROGRAM and len(raw) == 82:
            def opt(b: bytes) -> str | None:
                return str(Pubkey(b[4:36])) if b[0] else None
            info = {"mintAuthority": opt(raw[:36]), "supply": str(int.from_bytes(raw[36:44], "little")), "decimals": raw[44], "freezeAuthority": opt(raw[46:82])}
            return out | {"data": {"program": "spl-token", "parsed": {"type": "mint", "info": info}}}
        return out | {"data": [b64encode(raw).decode(), "base64"]}

    def _balances(self, keys: list[str]) -> tuple[list[int], list[dict[str, Any]]]:
        sol, tok = [], []
        for i, k in enumerate(keys):
            a = self.svm.get_account(P(k))
            sol.append(a.lamports if a else 0)
            if a and str(a.owner) == TOKEN_PROGRAM and len(a.data) == 165:
                info = self._show(a, "jsonParsed")["data"]["parsed"]["info"]
                tok.append({"accountIndex": i, "mint": info["mint"], "owner": info["owner"], "uiTokenAmount": info["tokenAmount"]})
        return sol, tok

    def rpc(self, method: str, params: list[Any]) -> Any:
        value = lambda v: {"context": {"slot": self.height}, "value": v}                                                    # noqa: E731
        if method == "getBalance":
            return value(self.lamports(params[0]))
        if method == "getAccountInfo":
            return value(self._account(params[0], params[1]["encoding"]))
        if method == "getMultipleAccounts":
            return value([self._account(k, params[1]["encoding"]) for k in params[0]])
        if method == "getTokenAccountsByOwner":
            mints = [params[1]["mint"]] if "mint" in params[1] else ([*self.known(params[0])] if params[1]["programId"] == TOKEN_PROGRAM else [])
            return value([{"pubkey": ata(params[0], m), "account": self._account(ata(params[0], m), "jsonParsed")} for m in mints
                          if self._account(ata(params[0], m), "jsonParsed")])
        if method == "getTokenLargestAccounts":
            rows = [(k, self._account(k, "jsonParsed")) for k in self.holders(params[0])]
            rows = [(k, int(a["data"]["parsed"]["info"]["tokenAmount"]["amount"])) for k, a in rows if a]
            return value([{"address": k, "amount": str(v)} for k, v in sorted(rows, key=lambda x: -x[1])[:20]])
        if method == "getLatestBlockhash":
            return value({"blockhash": str(self.svm.latest_blockhash()), "lastValidBlockHeight": self.height + 150})
        if method == "getBlockHeight":
            return self.height
        if method == "getRecentPrioritizationFees":
            return [{"slot": 1, "prioritizationFee": x} for x in (0, 1000, 60_000, 90_000)]
        if method == "simulateTransaction":
            r = self.svm.simulate_transaction(VersionedTransaction.from_bytes(b64decode(params[0])))
            if isinstance(r, FailedTransactionMetadata):
                return value({"err": str(r.err()), "logs": r.meta().logs(), "accounts": None, "unitsConsumed": 0})
            post = {str(k): a for k, a in r.post_accounts()}
            rows = [self._show(post[k], "base64") if k in post and post[k].lamports else None if k in post else self._account(k, "base64")
                    for k in params[1]["accounts"]["addresses"]]
            return value({"err": None, "logs": r.meta().logs(), "accounts": rows, "unitsConsumed": r.meta().compute_units_consumed()})
        if method == "sendTransaction":
            return self.send(params[0])
        if method == "getSignatureStatuses":
            t = self.txs.get(params[0][0])
            return value([{"slot": t["slot"], "err": t["meta"]["err"], "confirmationStatus": "confirmed"} if t else None])
        if method == "getTransaction":
            return self.txs.get(params[0])
        if method == "getSignaturesForAddress":
            return [{"signature": s, "slot": t["slot"], "err": t["meta"]["err"], "blockTime": 1_790_000_000} for s, t in self.txs.items()
                    if params[0] in [k["pubkey"] for k in t["transaction"]["message"]["accountKeys"]]][::-1]
        raise AssertionError(method)

    def send(self, raw: str) -> str:
        tx = VersionedTransaction.from_bytes(b64decode(raw))
        assert all(tx.verify_with_results()), "bad signature"
        sig = str(tx.signatures[0])
        self.sent.append(sig)
        if self.drop or sig in self.txs:
            return sig
        keys = [str(k) for k in tx.message.account_keys]
        sol0, tok0 = self._balances(keys)
        r = self.svm.send_transaction(tx)
        bad = isinstance(r, FailedTransactionMetadata)
        sol1, tok1 = self._balances(keys)
        self.height += 1
        self.txs[sig] = {"slot": self.height, "transaction": {"message": {"accountKeys": [{"pubkey": k} for k in keys]}},
                         "meta": {"err": str(r.err()) if bad else None, "fee": (r.meta() if bad else r).fee(), "preBalances": sol0, "postBalances": sol1,
                                  "preTokenBalances": tok0, "postTokenBalances": tok1}}
        self.svm.expire_blockhash()
        return sig

    mints: dict[str, None] = {}

    def known(self, _: str) -> list[str]:
        return list(self.mints)

    def holders(self, mint: str) -> list[str]:
        return [self.vault(mint), *self.extra.get(mint, [])]

    extra: dict[str, list[str]] = {}


class World:
    """Answers every HTTP request of the product, by host name."""

    def __init__(self) -> None:
        self.chain = Chain()
        self.sol_usd = 200.0
        self.market: dict[str, dict[str, Any]] = {}
        self.telegram: list[tuple[str, dict[str, Any]]] = []
        self.stripe: dict[str, dict[str, Any]] = {}
        self.down: set[str] = set()
        self.calls: dict[str, int] = defaultdict(int)
        self.slip = 1.0                                    # what the pool really pays, relative to the quote
        self.impact = 0.004
        self.recent: list[str] = []
        self.updates: list[dict[str, Any]] = []

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def token(self, symbol: str = "TEST", price: float = 0.01, **market: Any) -> str:
        chain_kw = {k: market.pop(k) for k in ("freeze", "mintable") if k in market}
        mint = self.chain.new_token(**chain_kw)
        self.chain.mints = {**self.chain.mints, mint: None}
        self.market[mint] = {"symbol": symbol, "price": price, "liquidity": 250_000, "mcap": 2_000_000, "v1h": 120_000, "change_1h": 12.0, "age_h": 48,
                             "buyers": 700, "sellers": 400, "holders": 5200, **market}
        return mint

    def rate(self, a: str, b: str) -> float:
        """How many raw units of b one raw unit of a is worth."""
        def usd(m: str) -> float:
            return self.sol_usd / 1e9 if m == WSOL else self.market[m]["price"] / 1e6
        return usd(a) / usd(b)

    def _jup(self, mint: str) -> dict[str, Any]:
        from datetime import UTC, datetime, timedelta
        m = self.market[mint]
        v, b, s = m["v1h"], m["buyers"], m["sellers"]
        stats = {"priceChange": m["change_1h"], "holderChange": 4.0, "liquidityChange": m.get("liq_change", 1.0), "buyVolume": v * .6, "sellVolume": v * .4,
                 "buyOrganicVolume": v * .3, "sellOrganicVolume": v * .2, "numBuys": b * 2, "numSells": s * 2, "numTraders": b + s}
        return {"id": mint, "name": m.get("name", m["symbol"] + " coin"), "symbol": m["symbol"], "icon": "https://img.example/x.png", "decimals": 6, "holderCount": m["holders"],
                "firstPool": {"id": "pool", "createdAt": (datetime.now(UTC) - timedelta(hours=m["age_h"])).isoformat()}, "launchpad": "pump.fun",
                "audit": {"mintAuthorityDisabled": True, "freezeAuthorityDisabled": True, "topHoldersPercentage": 12.0, "devBalancePercentage": 1.0},
                "organicScore": 70, "usdPrice": m["price"], "mcap": m["mcap"], "fdv": m["mcap"], "liquidity": m["liquidity"],
                "stats5m": {**stats, "priceChange": 2.0, "buyVolume": v * .08, "sellVolume": v * .05}, "stats1h": stats,
                "stats6h": {**stats, "buyVolume": v * 2, "sellVolume": v}, "stats24h": {**stats, "buyVolume": v * 6, "sellVolume": v * 4}}

    def _dex(self, mint: str) -> dict[str, Any]:
        m = self.market[mint]
        return {"chainId": "solana", "dexId": "raydium", "pairAddress": "Pair" + mint[4:], "baseToken": {"address": mint, "symbol": m["symbol"], "name": m["symbol"] + " coin"},
                "priceUsd": str(m["price"]), "liquidity": {"usd": m["liquidity"]}, "marketCap": m["mcap"], "fdv": m["mcap"],
                "volume": {"m5": m["v1h"] * .13, "h1": m["v1h"], "h6": m["v1h"] * 3, "h24": m["v1h"] * 10}, "priceChange": {"m5": 2, "h1": m["change_1h"], "h6": 20, "h24": 40},
                "txns": {"m5": {"buys": 60, "sells": 40}, "h1": {"buys": m["buyers"] * 2, "sells": m["sellers"] * 2}}, "boosts": {"active": 1} if m.get("boost") else None}

    def _build(self, q: dict[str, str]) -> dict[str, Any]:
        a, b, amount, slip, taker = q["inputMint"], q["outputMint"], int(q["amount"]), int(q["slippageBps"]), q["taker"]
        quoted = int(amount * self.rate(a, b) * (1 - self.impact))
        c, me, wsol = self.chain, P(taker), ata(taker, WSOL)
        c.approve(b, taker, int(quoted * 2))
        setup = [create_ata(taker, taker, WSOL, TOKEN_PROGRAM)]
        if a == WSOL:
            setup += [transfer(TransferParams(from_pubkey=me, to_pubkey=P(wsol), lamports=amount)), token_ix(b"\x11", (wsol, False, True)),
                      create_ata(taker, taker, b, TOKEN_PROGRAM)]
        paid = int(quoted * self.slip)
        data = b"routexxx" + amount.to_bytes(8, "little") + paid.to_bytes(8, "little") + min(slip, 10_000).to_bytes(2, "little") + b"\0"
        keys = [(ata(taker, a), 0, 1), (c.vault(a), 0, 1), (c.vault(b), 0, 1), (ata(taker, b), 0, 1), (taker, 1, 0), (TOKEN_PROGRAM, 0, 0)]
        swap = Instruction(P(JUPITER), data, [AccountMeta(P(k), bool(s), bool(w)) for k, s, w in keys])
        return {"inputMint": a, "outputMint": b, "inAmount": str(amount), "outAmount": str(quoted), "otherAmountThreshold": str(quoted * (10_000 - slip) // 10_000),
                "swapMode": "ExactIn", "slippageBps": slip, "priceImpactPct": str(self.impact), "routePlan": [{"swapInfo": {"label": "Raydium"}, "percent": 100}],
                "computeBudgetInstructions": [], "setupInstructions": [as_json(i) for i in setup], "swapInstruction": as_json(swap),
                "cleanupInstruction": as_json(token_ix(b"\x09", (wsol, False, True), (taker, False, True), (taker, True, False))), "otherInstructions": [],
                "addressesByLookupTableAddress": {}}

    def handle(self, r: httpx.Request) -> httpx.Response:
        host, path, q = r.url.host, r.url.path, {k: v[0] for k, v in parse_qs(r.url.query.decode()).items()}
        self.calls[f"{host}{path}"] += 1
        if host in self.down:
            return httpx.Response(503, json={"error": "down"})
        ok = lambda d: httpx.Response(200, json=d)                                                                           # noqa: E731
        if host == "rpc.test":
            b = json.loads(r.content)
            return ok({"jsonrpc": "2.0", "id": 1, "result": self.chain.rpc(b["method"], b["params"])})
        if host == "jupiter.test":
            if path == "/tokens/v2/recent":
                return ok([self._jup(m) for m in self.recent])
            if path.startswith("/tokens/v2/toptrending"):
                return ok([self._jup(m) for m in self.market])
            if path == "/tokens/v2/search":
                words = q["query"].split(",")
                return ok([self._jup(m) for m in self.market if m in words or self.market[m]["symbol"].lower() == q["query"].lower()])
            if path == "/price/v3":
                have = {WSOL: self.sol_usd, **{m: x["price"] for m, x in self.market.items() if x["price"]}}
                return ok({m: {"usdPrice": have[m], "decimals": 6} for m in q["ids"].split(",") if m in have})
            if path == "/swap/v2/order":
                if self.market.get(q["inputMint"], {}).get("honeypot"):
                    return httpx.Response(400, json={"error": "Could not find any route"})
                return ok({"outAmount": str(int(int(q["amount"]) * self.rate(q["inputMint"], q["outputMint"]) * 0.99)), "priceImpactPct": "0.01", "transaction": None})
            if path == "/swap/v2/build":
                return ok(self._build(q))
        if host == "dex.test":
            if path.startswith("/tokens/v1/solana/"):
                return ok([self._dex(m) for m in path.rsplit("/", 1)[1].split(",") if m in self.market and self.market[m]["price"]])
            return ok([{"chainId": "solana", "tokenAddress": m} for m, x in self.market.items() if x.get("boost")])
        if host == "gecko.test":
            if "/ohlcv/" in path:
                from math import sin
                from time import time
                start, last = int(time()) // 3600 * 3600 - 119 * 3600, next((m["price"] for a, m in self.market.items() if a[4:] in path), 1.0)
                level = [last * (0.6 + 0.4 * i / 119 + 0.08 * sin(i / 5) + 0.05 * sin(i * 1.7)) for i in range(121)]
                return ok({"data": {"attributes": {"ohlcv_list": [[start + 3600 * i, level[i], max(level[i:i + 2]) * 1.03, min(level[i:i + 2]) * 0.97, level[i + 1], 4000 + 3000 * abs(sin(i))]
                                                                 for i in range(119, -1, -1)]}}})
            return ok({"data": [], "included": []})
        if host == "stripe.test":
            if r.method == "POST" and path == "/v1/checkout/sessions":
                f = {k: v[0] for k, v in parse_qs(r.content.decode()).items()}
                sid = f"cs_test_{len(self.stripe) + 1}"
                self.stripe[sid] = {"id": sid, "object": "checkout.session", "url": f"https://checkout.stripe.test/{sid}", "payment_status": "unpaid", "payment_intent": f"pi_{sid}",
                                    "amount_total": int(f["line_items[0][price_data][unit_amount]"]), "currency": f["line_items[0][price_data][currency]"],
                                    "client_reference_id": f["client_reference_id"]}
                return ok(self.stripe[sid])
            return ok(self.stripe[path.rsplit("/", 1)[1]])
        if host == "telegram.test":
            method = path.rsplit("/", 1)[1]
            if method == "getUpdates":
                return ok({"ok": True, "result": [u for u in self.updates if u["update_id"] >= json.loads(r.content)["offset"]]})
            self.telegram.append((method, json.loads(r.content or b"{}")))
            return ok({"ok": True, "result": {"message_id": len(self.telegram), "username": "ReportIntelBot"}})
        return httpx.Response(404, json={"error": f"unknown {host}{path}"})

    def messages(self, chat: int | None = None) -> list[str]:
        return [re.sub(r"<[^>]+>", "", b["text"]) for m, b in self.telegram if "text" in b and (chat is None or b.get("chat_id") == chat)]


__all__ = ["ATA_PROGRAM", "SOL", "Chain", "Signature", "World"]
