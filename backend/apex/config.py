"""Settings from environment variables or the project's .env file."""

from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class DataMode(StrEnum):
    LIVE = "live"
    SIMULATED = "simulated"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="APEX_", env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    port: int = Field(8787, ge=1, le=65535)  # this PC only, always on 127.0.0.1
    lan: bool = False  # also listen on the home network, with HTTPS and for paired devices only
    lan_port: int = Field(8788, ge=1, le=65535)
    allowed_hosts: str = ""
    data_mode: DataMode = DataMode.LIVE
    data_dir: Path = PROJECT_ROOT / "data"
    frontend_dir: Path = PROJECT_ROOT / "frontend" / "dist"

    lan_address: str = ""  # empty: found automatically; set it when the PC has several network adapters
    cert_dir: Path = PROJECT_ROOT / "certs"

    coingecko_key: SecretStr | None = None
    coincap_key: SecretStr | None = None
    alphavantage_key: SecretStr | None = None
    stooq_key: SecretStr | None = None

    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = ""

    sim_ollama: bool = False  # simulated mode only: a scripted stand-in for the local model
    background_jobs: bool = True

    @field_validator("coingecko_key", "coincap_key", "alphavantage_key", "stooq_key", mode="before")
    @classmethod
    def _blank_is_none(cls, value):
        return None if value in ("", None) else value

    @property
    def simulated(self) -> bool:
        return self.data_mode is DataMode.SIMULATED

    @property
    def db_path(self) -> Path:
        """Simulated data has its own file so it can never mix with real history."""
        return self.data_dir / ("apex-simulated.db" if self.simulated else "apex.db")

    @property
    def extra_hosts(self) -> list[str]:
        return [h.strip().lower() for h in self.allowed_hosts.split(",") if h.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
