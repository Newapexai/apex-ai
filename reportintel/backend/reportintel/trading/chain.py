"""Builds Solana transactions and reads their results. No keys in here."""

from base64 import b64decode, b64encode
from dataclasses import dataclass
from typing import Any

from solders.address_lookup_table_account import AddressLookupTableAccount
from solders.compute_budget import set_compute_unit_limit, set_compute_unit_price
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.message import MessageV0
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction import VersionedTransaction

from ..providers.rpc import TOKEN_PROGRAM, WSOL

ATA_PROGRAM = Pubkey.from_string("ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL")
SYSTEM_PROGRAM = Pubkey.from_string("11111111111111111111111111111111")
BASE_FEE = 5000
MAX_UNITS = 1_400_000


def ata(owner: str, mint: str, program: str = TOKEN_PROGRAM) -> str:
    seeds = [bytes(Pubkey.from_string(x)) for x in (owner, program, mint)]
    return str(Pubkey.find_program_address(seeds, ATA_PROGRAM)[0])


def create_ata(payer: str, owner: str, mint: str, program: str) -> Instruction:
    """Idempotent: does nothing when the account exists."""
    keys = [
        (payer, True, True),
        (ata(owner, mint, program), False, True),
        (owner, False, False),
        (mint, False, False),
        (str(SYSTEM_PROGRAM), False, False),
        (program, False, False),
    ]
    return Instruction(ATA_PROGRAM, bytes([1]), [AccountMeta(Pubkey.from_string(k), s, w) for k, s, w in keys])


def close_account(account: str, owner: str, program: str) -> Instruction:
    """Gives the rent of an empty token account back to its owner."""
    o = Pubkey.from_string(owner)
    return Instruction(
        Pubkey.from_string(program),
        bytes([9]),
        [AccountMeta(Pubkey.from_string(account), False, True), AccountMeta(o, False, True), AccountMeta(o, True, False)],
    )


def transfer_checked(source: str, mint: str, dest: str, owner: str, amount: int, decimals: int, program: str) -> Instruction:
    k = [(source, False, True), (mint, False, False), (dest, False, True), (owner, True, False)]
    return Instruction(
        Pubkey.from_string(program),
        bytes([12]) + amount.to_bytes(8, "little") + bytes([decimals]),
        [AccountMeta(Pubkey.from_string(p), s, w) for p, s, w in k],
    )


def from_json(ix: dict[str, Any]) -> Instruction:
    return Instruction(
        Pubkey.from_string(ix["programId"]),
        b64decode(ix["data"]),
        [AccountMeta(Pubkey.from_string(a["pubkey"]), bool(a["isSigner"]), bool(a["isWritable"])) for a in ix["accounts"]],
    )


def unsigned(payer: str, instructions: list[Instruction], tables: dict[str, list[str]], blockhash: str, units: int, unit_price: int) -> str:
    head = [set_compute_unit_limit(units), set_compute_unit_price(unit_price)]
    luts = [AddressLookupTableAccount(Pubkey.from_string(k), [Pubkey.from_string(a) for a in v]) for k, v in tables.items()]
    msg = MessageV0.try_compile(Pubkey.from_string(payer), head + instructions, luts, Hash.from_string(blockhash))
    return b64encode(bytes(VersionedTransaction.populate(msg, [Signature.default()] * msg.header.num_required_signatures))).decode()


@dataclass(frozen=True)
class Fill:
    tokens: int  # change of the token balance, positive after a purchase
    lamports: int  # change of the SOL balance without account rent, fees included, negative after a purchase
    fee: int
    slot: int
    decimals: int | None = None


def read_fill(tx: dict[str, Any], wallet: str, mint: str) -> Fill:
    """What really happened to one wallet, from the balances before and after as the blockchain recorded them.

    Rent that moves between the wallet and its own token accounts is neither cost nor profit, so those accounts are counted too."""
    meta, keys = tx["meta"], [k["pubkey"] if isinstance(k, dict) else k for k in tx["transaction"]["message"]["accountKeys"]]
    keys += (
        [*(meta.get("loadedAddresses") or {}).get("writable", []), *(meta.get("loadedAddresses") or {}).get("readonly", [])]
        if len(keys) < len(meta["preBalances"])
        else []
    )
    tokens, decimals, own = 0, None, {keys.index(wallet)} if wallet in keys else set()
    for sign, rows in ((-1, meta.get("preTokenBalances") or []), (1, meta.get("postTokenBalances") or [])):
        for r in rows:
            if r.get("owner") == wallet and r["mint"] in (mint, WSOL):
                own.add(r["accountIndex"])
                if r["mint"] == mint:
                    tokens += sign * int(r["uiTokenAmount"]["amount"])
                    decimals = int(r["uiTokenAmount"]["decimals"])
    lamports = sum(meta["postBalances"][i] - meta["preBalances"][i] for i in own)
    return Fill(tokens=tokens, lamports=lamports, fee=int(meta["fee"]), slot=int(tx["slot"]), decimals=decimals)
