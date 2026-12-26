"""The text a customer signs in Phantom. API, dashboard and signer build it from the same fields, so what is shown is what is enforced."""

from datetime import UTC, datetime, timedelta

from pydantic import BaseModel, ConfigDict, Field
from solders.pubkey import Pubkey
from solders.signature import Signature

LAMPORTS = 1_000_000_000
MAX_DAYS = 90


class Mandate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    owner: str = Field(min_length=32, max_length=44)
    wallet: str = Field(min_length=32, max_length=44)
    max_trade_lamports: int = Field(gt=0, le=1000 * LAMPORTS)
    max_day_lamports: int = Field(gt=0, le=10_000 * LAMPORTS)
    max_slippage_bps: int = Field(ge=10, le=3000)
    expires: int  # unix seconds
    nonce: str = Field(pattern=r"^[0-9a-f]{16,64}$")

    def text(self) -> str:
        def sol(x: int) -> str:
            return f"{x / LAMPORTS:.9f}".rstrip("0").rstrip(".")

        return "\n".join(
            [
                "ReportIntel trading authorisation",
                "",
                "I allow ReportIntel to buy and sell Solana tokens with my trading wallet, automatically, within these limits:",
                "",
                f"Owner: {self.owner}",
                f"Trading wallet: {self.wallet}",
                f"Maximum per purchase: {sol(self.max_trade_lamports)} SOL",
                f"Maximum per 24 hours: {sol(self.max_day_lamports)} SOL",
                f"Maximum slippage: {self.max_slippage_bps / 100:g}%",
                f"Valid until: {datetime.fromtimestamp(self.expires, UTC):%Y-%m-%d %H:%M} UTC",
                f"Nonce: {self.nonce}",
                "",
                "Withdrawals from the trading wallet go only to the owner address above.",
                "This signature moves no funds from my own wallet. I can withdraw it at any time. I may lose the whole amount in the trading wallet.",
            ]
        )


def verify(address: str, message: str, signature: str) -> bool:
    try:
        return Signature.from_string(signature).verify(Pubkey.from_string(address), message.encode())
    except ValueError:
        return False


def expiry(days: int) -> int:
    return int((datetime.now(UTC) + timedelta(days=min(days, MAX_DAYS))).timestamp())
