"""The signer: a separate process with its own storage and its own key. It is the only place where private keys of trading wallets exist.

It does not trust the rest of the platform. Before it signs, it checks the customer's own signed authorisation, the content of the
transaction, and the effect of the transaction in a simulation on its own connection to Solana. Withdrawals can go only to the owner's
address that was fixed when the wallet was created. There is no way to export a key."""

import asyncio
import json
import secrets
import sqlite3
import time
from base64 import b64decode, b64encode
from pathlib import Path
from typing import Any

from solders.hash import Hash
from solders.keypair import Keypair
from solders.message import MessageV0
from solders.pubkey import Pubkey
from solders.system_program import TransferParams, transfer
from solders.transaction import VersionedTransaction

from ..crypt import seal, unseal
from ..errors import AppError
from ..providers.http import ProviderClient
from ..providers.rpc import TOKEN_2022, TOKEN_PROGRAM, WSOL, SolanaRpc
from ..trading.chain import BASE_FEE, ata, close_account, create_ata, transfer_checked
from .inspect import JUPITER, Refused, inspect, token_account
from .mandate import MAX_DAYS, Mandate, verify

RENT = 2_100_000  # one token account, rounded up
DAY = 86_400

SCHEMA = """
CREATE TABLE IF NOT EXISTS wallets(address TEXT PRIMARY KEY, owner TEXT NOT NULL, sealed TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS mandates(address TEXT PRIMARY KEY REFERENCES wallets, body TEXT NOT NULL, signature TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS nonces(nonce TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS spends(signature TEXT PRIMARY KEY, address TEXT NOT NULL, ts INTEGER NOT NULL, lamports INTEGER NOT NULL, height INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS spends_by_wallet ON spends(address, ts);
CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, address TEXT, action TEXT NOT NULL, detail TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS state(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class PlainClient(ProviderClient):
    """The signer shares nothing with the platform, not even Redis."""

    async def _slot(self) -> None: ...
    async def _note(self, ok: bool, ms: float, error: str = "", trouble: bool = True) -> None: ...


class OwnRpc(SolanaRpc):
    def __init__(self, urls: list[str], transport: Any = None):
        self.closed = {}
        self.clients = [(PlainClient(f"rpc-{i}", "", 100, transport=transport, timeout=20), u) for i, u in enumerate(urls)]


class Signer:
    def __init__(self, master_key: str, db: str, rpc: SolanaRpc, swap_program: str = JUPITER, backup_dir: str = ""):
        if db != ":memory:":
            Path(db).parent.mkdir(parents=True, exist_ok=True)
        self.master, self.rpc, self.swap_program = master_key, rpc, swap_program
        self.db = sqlite3.connect(db, isolation_level=None, check_same_thread=False)
        self.db.executescript("PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL;" + SCHEMA)
        self.lock = asyncio.Lock()
        self.backup_dir = Path(backup_dir) if backup_dir else None
        self._check_master_key()
        self._check_not_lost()
        self.backup()

    def _check_master_key(self) -> None:
        """A wrong master key must be noticed at the start, not when a customer wants to withdraw."""
        row = self.db.execute("SELECT value FROM state WHERE key='key_check'").fetchone()
        if row is None:
            if self.db.execute("SELECT 1 FROM wallets LIMIT 1").fetchone():
                self._wallet(self.db.execute("SELECT address FROM wallets LIMIT 1").fetchone()[0])
            self.db.execute("INSERT INTO state VALUES('key_check',?)", (seal(self.master, b"ok", "key_check"),))
        else:
            unseal(self.master, row[0], "key_check")

    def _count(self, path: Path) -> int:
        """Wallets in a copy. They are never deleted, so a copy with more of them is always the better one."""
        if not path.exists():
            return 0
        db = sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True)
        try:
            return db.execute("SELECT count(*) FROM wallets").fetchone()[0]
        finally:
            db.close()

    def _check_not_lost(self) -> None:
        """An empty or old database next to a fuller backup means a lost disk. Going on would replace the backup, and the customers' wallets with it."""
        if self.backup_dir is None:
            return
        have = self.db.execute("SELECT count(*) FROM wallets").fetchone()[0]
        saved = self._count(self.backup_dir / "signer-latest.db")
        if saved > have:
            raise RuntimeError(
                f"The backup holds {saved} trading wallets, the database only {have}. Restore the backup first, see docs/DEPLOYMENT.md. Nothing was changed."
            )

    def backup(self) -> None:
        """Copies the database with the encrypted wallets: one file per day and the newest state. Without the master key a copy is useless,
        and without a copy a broken disk would cost the customers their trading wallets."""
        if self.backup_dir is None:
            return
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self._check_not_lost()
        for name in (f"signer-{time.strftime('%Y-%m-%d')}.db", "signer-latest.db"):
            part = self.backup_dir / (name + ".part")
            with sqlite3.connect(part) as target:
                self.db.backup(target)
            target.close()
            part.replace(self.backup_dir / name)
        for old in sorted(self.backup_dir.glob("signer-2*.db"))[:-30]:
            old.unlink()

    def _log(self, address: str | None, action: str, **detail: Any) -> None:
        self.db.execute("INSERT INTO log(ts,address,action,detail) VALUES(?,?,?,?)", (int(time.time()), address, action, json.dumps(detail)))

    def _wallet(self, address: str) -> tuple[Keypair, str]:
        row = self.db.execute("SELECT owner, sealed FROM wallets WHERE address=?", (address,)).fetchone()
        if not row:
            raise AppError("This trading wallet does not exist.", 404)
        return Keypair.from_bytes(unseal(self.master, row[1], f"{address}|{row[0]}")), row[0]

    # Wallets and authorisations

    def create(self, owner: str, message: str, signature: str) -> str:
        """The owner proves with a signature that the withdrawal address is theirs."""
        if f"\nOwner: {owner}\n" not in message or not verify(owner, message, signature):
            raise AppError("The owner's signature is not valid.")
        pair = Keypair()
        address = str(pair.pubkey())
        self.db.execute(
            "INSERT INTO wallets VALUES(?,?,?,?)", (address, owner, seal(self.master, bytes(pair), f"{address}|{owner}"), int(time.time()))
        )
        self._log(address, "wallet.created", owner=owner)
        self.backup()  # before anybody can send money to the new address
        return address

    def authorise(self, m: Mandate, signature: str) -> None:
        _, owner = self._wallet(m.wallet)
        t = int(time.time())
        if m.owner != owner or not verify(owner, m.text(), signature):
            raise AppError("The authorisation is not signed by the owner of this wallet.")
        if not t < m.expires <= t + (MAX_DAYS + 1) * DAY or m.max_trade_lamports > m.max_day_lamports:
            raise AppError("The limits or the period of the authorisation are not valid.")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            # A nonce works once, so a revoked authorisation cannot be brought back by sending it again.
            self.db.execute("INSERT INTO nonces VALUES(?)", (m.nonce,))
            self.db.execute("INSERT OR REPLACE INTO mandates VALUES(?,?,?,0)", (m.wallet, m.model_dump_json(), signature))
            self._log(m.wallet, "mandate.accepted", **m.model_dump())
            self.db.execute("COMMIT")
        except sqlite3.IntegrityError as e:
            self.db.execute("ROLLBACK")
            raise AppError("This authorisation was already used. Please sign a new one.") from e

    def revoke(self, address: str) -> None:
        self.db.execute("UPDATE mandates SET revoked=1 WHERE address=?", (address,))
        self._log(address, "mandate.revoked")
        self.backup()  # a restored copy must not bring an ended authorisation back

    def halt(self, on: bool) -> None:
        self.db.execute("INSERT OR REPLACE INTO state VALUES('halt',?)", ("1" if on else "0",))
        self._log(None, "halt", on=on)
        self.backup()

    def halted(self) -> bool:
        return self.db.execute("SELECT value FROM state WHERE key='halt'").fetchone() == ("1",)

    def mandate(self, address: str) -> Mandate:
        row = self.db.execute("SELECT body, signature, revoked FROM mandates WHERE address=?", (address,)).fetchone()
        if not row or row[2]:
            raise AppError("Trading is not authorised for this wallet. Please sign the authorisation in the dashboard.", 403)
        m = Mandate(**json.loads(row[0]))
        # Checked again every time: a changed row in the database is worthless without the owner's signature.
        if not verify(m.owner, m.text(), row[1]) or m.wallet != address:
            raise AppError("The stored authorisation is damaged.", 403)
        if m.expires <= time.time():
            raise AppError("The trading authorisation has expired. Please sign a new one in the dashboard.", 403)
        return m

    def spent(self, address: str) -> int:
        since = int(time.time()) - DAY
        return self.db.execute("SELECT COALESCE(SUM(lamports),0) FROM spends WHERE address=? AND ts>?", (address, since)).fetchone()[0]

    # Signing

    async def sign_swap(
        self, address: str, side: str, mint: str, token_program: str, amount_in: int, min_out: int, tx: str, last_valid_height: int
    ) -> dict[str, str]:
        if self.halted():
            raise AppError("Trading is stopped for the whole platform.", 403)
        if side not in ("buy", "sell") or token_program not in (TOKEN_PROGRAM, TOKEN_2022) or amount_in <= 0 or min_out <= 0 or mint == WSOL:
            raise AppError("The order is not valid.")
        async with self.lock:
            m = self.mandate(address)
            pair, _ = self._wallet(address)
            if side == "buy":
                if amount_in > m.max_trade_lamports:
                    raise AppError("The purchase is above the authorised maximum per trade.", 403)
                if self.spent(address) + amount_in > m.max_day_lamports:
                    raise AppError("The authorised maximum for 24 hours is reached.", 403)
            try:
                msg, fee = inspect(tx, address, side, amount_in, min_out, m.max_slippage_bps, self.swap_program)
                await self._simulate(tx, address, side, mint, token_program, amount_in, min_out, m.max_slippage_bps, fee)
            except Refused as e:
                self._log(address, "refused", side=side, mint=mint, reason=str(e))
                raise AppError(f"The signer refused the transaction: {e}.", 403) from e
            signed = VersionedTransaction(msg, [pair])
            sig = str(signed.signatures[0])
            if side == "buy":
                self.db.execute("INSERT OR IGNORE INTO spends VALUES(?,?,?,?,?)", (sig, address, int(time.time()), amount_in, last_valid_height))
            self._log(address, "signed", side=side, mint=mint, amount_in=amount_in, min_out=min_out, signature=sig)
            return {"tx": b64encode(bytes(signed)).decode(), "signature": sig}

    async def _simulate(
        self, tx: str, wallet: str, side: str, mint: str, program: str, amount_in: int, min_out: int, slippage_bps: int, fee: int
    ) -> None:
        watch = [wallet, ata(wallet, WSOL), ata(wallet, mint, program)]
        before = (await self.rpc.call("getMultipleAccounts", watch, {"encoding": "base64", "commitment": "confirmed"}))["value"]
        sim = await self.rpc.simulate(tx, watch)
        if sim.get("err"):
            raise Refused(f"the simulation failed ({json.dumps(sim['err'])[:120]})")

        def state(rows: list[dict[str, Any] | None]) -> tuple[int, int]:
            """SOL of the wallet and its wrapped SOL, and tokens. Token accounts must still belong to the wallet."""
            sol, tokens = (rows[0] or {}).get("lamports", 0) + (rows[1] or {}).get("lamports", 0), 0
            for row, want in ((rows[1], WSOL), (rows[2], mint)):
                if row and row["owner"] in (TOKEN_PROGRAM, TOKEN_2022):
                    m, owner, amount = token_account(b64decode(row["data"][0]))
                    if m != want or owner != wallet:
                        raise Refused("a token account would change its owner")
                    tokens = amount if want == mint else tokens
            return sol, tokens

        (sol0, tok0), (sol1, tok1) = state(before), state(sim["accounts"])
        costs = fee + BASE_FEE + 2 * RENT
        got = tok1 - tok0 if side == "buy" else sol1 - sol0 + costs
        paid = sol0 - sol1 - costs if side == "buy" else tok0 - tok1
        if paid > amount_in:
            raise Refused("the transaction would spend more than agreed")
        if got < min_out:
            raise Refused("the transaction would bring less than agreed")
        # A sale can also bring back the rent of closed accounts. That is not part of the price.
        fair = got if side == "buy" else sol1 - sol0 - 2 * RENT
        if min_out < fair * (10_000 - slippage_bps) // 10_000 * 98 // 100:
            raise Refused("the agreed minimum is too far below the current price")

    async def release(self, signature: str) -> bool:
        """Gives the daily allowance back when a purchase never happened. The signer looks that up itself."""
        row = self.db.execute("SELECT height FROM spends WHERE signature=?", (signature,)).fetchone()
        if not row:
            return False
        status = await self.rpc.status(signature)
        gone = bool(status and status.get("err")) or (status is None and await self.rpc.block_height() > row[0] + 150)
        if gone:
            self.db.execute("DELETE FROM spends WHERE signature=?", (signature,))
            self._log(None, "released", signature=signature)
        return gone

    async def withdraw(self, address: str, asset: str, amount: int | None) -> dict[str, Any]:
        """To the owner's address and nowhere else. Works without an authorisation, during a stop and without a subscription."""
        async with self.lock:
            pair, owner = self._wallet(address)
            blockhash, height = await self.rpc.latest_blockhash()
            me, balance = pair.pubkey(), await self.rpc.balance(address)
            if asset == "SOL":
                amount = balance - BASE_FEE if amount is None else amount
                if amount <= 0 or amount + BASE_FEE > balance:
                    raise AppError("There is not enough SOL in the trading wallet.")
                ixs = [transfer(TransferParams(from_pubkey=me, to_pubkey=Pubkey.from_string(owner), lamports=amount))]
            else:
                mine = [a for a in await self.rpc.token_accounts(address) if a["mint"] == asset and a["raw"] > 0]
                if not mine:
                    raise AppError("This token is not in the trading wallet.")
                a = max(mine, key=lambda x: x["raw"])
                everything = amount is None or amount == a["raw"]
                amount = a["raw"] if everything else amount
                if not 0 < amount <= a["raw"]:
                    raise AppError("There are not enough tokens in the trading wallet.")
                if balance < BASE_FEE + RENT:
                    raise AppError("The trading wallet needs about 0.0022 SOL for the network fee of this withdrawal.")
                ixs = [
                    create_ata(address, owner, asset, a["program"]),
                    transfer_checked(a["account"], asset, ata(owner, asset, a["program"]), address, amount, a["decimals"], a["program"]),
                ]
                if everything and a["program"] == TOKEN_PROGRAM:
                    ixs.append(close_account(a["account"], address, a["program"]))
            tx = VersionedTransaction(MessageV0.try_compile(me, ixs, [], Hash.from_string(blockhash)), [pair])
            sig = str(tx.signatures[0])
            self._log(address, "withdrawal", asset=asset, amount=amount, to=owner, signature=sig)
            return {"tx": b64encode(bytes(tx)).decode(), "signature": sig, "amount": amount, "to": owner, "last_valid_height": height}


def new_nonce() -> str:
    return secrets.token_hex(16)
