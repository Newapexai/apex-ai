"""All configuration comes from the environment. Production refuses to start with a missing or example secret."""

from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "development-only-secret-do-not-deploy"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RI_", env_file=".env", extra="ignore")

    env: Literal["dev", "production"] = "dev"
    database_url: str = "postgresql+asyncpg://reportintel:reportintel@127.0.0.1:5432/reportintel"
    redis_url: str = "redis://127.0.0.1:6379/0"
    public_url: str = "http://localhost:3000"
    log_level: str = "INFO"

    key_pepper: str = DEV_SECRET  # HMAC key for activation codes
    data_key: str = DEV_SECRET  # encrypts sensitive configuration in the database

    telegram_token: str = ""
    telegram_url: str = "https://api.telegram.org"
    telegram_bot_username: str = "ReportIntelBot"
    telegram_admin_ids: str = ""  # comma separated Telegram user ids

    rpc_urls: str = "https://api.mainnet-beta.solana.com"  # comma separated, first is preferred
    jupiter_url: str = "https://api.jup.ag"
    jupiter_api_key: str = ""
    dexscreener_url: str = "https://api.dexscreener.com"
    gecko_url: str = "https://api.geckoterminal.com/api/v2"
    birdeye_url: str = "https://public-api.birdeye.so"
    birdeye_api_key: str = ""

    signer_url: str = "http://127.0.0.1:8900"
    signer_secret: str = DEV_SECRET  # authenticates API and worker to the signer

    stripe_url: str = "https://api.stripe.com"
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""

    llm_url: str = ""  # optional, an Ollama server; explanations work without it
    llm_model: str = "llama3.2:3b"

    scan_interval_s: int = 45
    position_interval_s: int = 10
    global_max_trade_sol: float = 5.0  # platform ceiling, above every customer's own limit

    @property
    def rpc_list(self) -> list[str]:
        return [u.strip() for u in self.rpc_urls.split(",") if u.strip()]

    @property
    def admin_ids(self) -> set[int]:
        return {int(x) for x in self.telegram_admin_ids.split(",") if x.strip()}

    @property
    def production(self) -> bool:
        return self.env == "production"

    @model_validator(mode="after")
    def _production_is_safe(self) -> "Settings":
        if self.env == "production":
            weak = [n for n in ("key_pepper", "data_key", "signer_secret") if getattr(self, n) == DEV_SECRET or len(getattr(self, n)) < 32]
            if weak:
                raise ValueError("set a random value of at least 32 characters for: " + ", ".join("RI_" + w.upper() for w in weak))
            if len({self.key_pepper, self.data_key, self.signer_secret}) < 3:
                raise ValueError("RI_KEY_PEPPER, RI_DATA_KEY and RI_SIGNER_SECRET must differ")
            if not self.public_url.startswith("https://") and self.public_url != "http://localhost":  # the own computer needs no https
                raise ValueError("RI_PUBLIC_URL must be https in production")
        return self


@lru_cache
def settings() -> Settings:
    return Settings()
