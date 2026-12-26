"""Reads an unsigned transaction before it is signed. Everything that is not explicitly allowed is refused."""

from base64 import b64decode

from solders.message import MessageV0
from solders.pubkey import Pubkey
from solders.transaction import VersionedTransaction

from ..providers.rpc import TOKEN_2022, TOKEN_PROGRAM, WSOL
from ..trading.chain import ATA_PROGRAM, SYSTEM_PROGRAM, ata

JUPITER = "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4"
COMPUTE_BUDGET = "ComputeBudget111111111111111111111111111111"
MAX_PRIORITY = 20_000_000


class Refused(Exception):
    pass


def _need(ok: bool, why: str) -> None:
    if not ok:
        raise Refused(why)


def inspect(
    tx_b64: str, wallet: str, side: str, amount_in: int, min_out: int, max_slippage_bps: int, swap_program: str = JUPITER
) -> tuple[MessageV0, int]:
    """Returns the message and its priority fee in lamports."""
    try:
        msg = VersionedTransaction.from_bytes(b64decode(tx_b64)).message
    except Exception as e:
        raise Refused("not a transaction") from e
    _need(isinstance(msg, MessageV0), "not a version 0 transaction")
    keys = [str(k) for k in msg.account_keys]
    _need(msg.header.num_required_signatures == 1 and keys[0] == wallet, "the trading wallet must be the only signer")

    def key(ix, n: int) -> str:
        _need(n < len(ix.accounts) and ix.accounts[n] < len(keys), "an account is hidden in a lookup table")
        return keys[ix.accounts[n]]

    units, price, wrapped, swaps, wsol = 200_000 * len(msg.instructions), 0, 0, 0, ata(wallet, WSOL)
    for ix in msg.instructions:
        _need(ix.program_id_index < len(keys), "a program is hidden in a lookup table")
        program, data = keys[ix.program_id_index], bytes(ix.data)
        if program == swap_program:
            swaps += 1
            if program == JUPITER:
                check_jupiter_args(data, amount_in, min_out, max_slippage_bps)
        elif program == COMPUTE_BUDGET:
            _need(data[:1] in (b"\x02", b"\x03", b"\x04"), "unknown compute budget instruction")
            if data[0] == 2:
                units = int.from_bytes(data[1:5], "little")
            elif data[0] == 3:
                price = int.from_bytes(data[1:9], "little")
        elif program == str(SYSTEM_PROGRAM):
            _need(side == "buy" and len(data) == 12 and data[:4] == b"\x02\0\0\0", "only wrapping SOL is allowed")
            _need(key(ix, 0) == wallet and key(ix, 1) == wsol, "SOL would go to a foreign address")
            wrapped += int.from_bytes(data[4:12], "little")
        elif program == str(ATA_PROGRAM):
            _need(data in (b"", b"\0", b"\1"), "unknown token account instruction")
            _need(key(ix, 2) == wallet, "a token account would be opened for somebody else")
        elif program in (TOKEN_PROGRAM, TOKEN_2022):
            _need(data in (b"\x09", b"\x11"), "only syncing and closing the own accounts is allowed")
            if data == b"\x09":
                _need(key(ix, 1) == wallet and key(ix, 2) == wallet, "closing an account would pay somebody else")
        else:
            raise Refused(f"program {program} is not allowed")
    _need(swaps == 1, "there must be exactly one swap")
    _need(wrapped <= amount_in, "more SOL would be wrapped than the purchase needs")
    fee = (units * price + 999_999) // 1_000_000
    _need(fee <= MAX_PRIORITY, "the priority fee is too high")
    return msg, fee


def check_jupiter_args(data: bytes, amount_in: int, min_out: int, max_slippage_bps: int) -> None:
    """Every exact-in route instruction of the program holds in_amount (u64), quoted_out_amount (u64) and slippage_bps (u16) in a row.
    The amount must occur with a plausible quote behind it, otherwise the instruction is one we do not know."""
    needle, at = amount_in.to_bytes(8, "little"), 8  # behind the 8 byte name of the instruction
    while (at := data.find(needle, at)) >= 0:
        quoted, slip = int.from_bytes(data[at + 8 : at + 16], "little"), int.from_bytes(data[at + 16 : at + 18], "little")
        if len(data) >= at + 18 and quoted >= min_out > 0 and slip <= 10_000:
            _need(slip <= max_slippage_bps, "the slippage is above the authorised limit")
            _need(quoted * (10_000 - slip) // 10_000 + 1 >= min_out, "the swap would accept less than was agreed")
            return
        at += 1
    raise Refused("the swap does not contain the agreed amount")


def token_account(raw: bytes) -> tuple[str, str, int]:
    """mint, owner, amount"""
    return str(Pubkey(raw[:32])), str(Pubkey(raw[32:64])), int.from_bytes(raw[64:72], "little")
