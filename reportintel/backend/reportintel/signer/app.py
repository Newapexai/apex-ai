"""HTTP front of the signer. Only the internal network may reach it, and every request is signed with a shared secret."""

import asyncio
import hashlib
import hmac
import logging
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .. import log
from ..config import DEV_SECRET
from ..errors import AppError
from .mandate import Mandate
from .service import OwnRpc, Signer


class SignerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RI_SIGNER_", env_file=".env.signer", extra="ignore")
    env: str = "dev"
    master_key: str = DEV_SECRET  # encrypts the private keys; exists only in this process
    secret: str = DEV_SECRET  # shared with API and worker
    db: str = "data/signer.db"
    backup_dir: str = ""  # on another disk, or copied away from there
    rpc_urls: str = "https://api.mainnet-beta.solana.com"

    @model_validator(mode="after")
    def _safe(self) -> "SignerSettings":
        if self.env == "production" and (
            min(len(self.master_key), len(self.secret)) < 32 or DEV_SECRET in (self.master_key, self.secret) or self.master_key == self.secret
        ):
            raise ValueError("RI_SIGNER_MASTER_KEY and RI_SIGNER_SECRET need different random values of at least 32 characters")
        return self


def mac(secret: str, ts: str, nonce: str, path: str, body: bytes) -> str:
    return hmac.new(secret.encode(), f"{ts}\n{nonce}\n{path}\n{hashlib.sha256(body).hexdigest()}".encode(), hashlib.sha256).hexdigest()


class Create(BaseModel):
    owner: str
    message: str
    signature: str


class Authorise(BaseModel):
    mandate: Mandate
    signature: str


class Swap(BaseModel):
    address: str
    side: str
    mint: str
    token_program: str
    amount_in: int
    min_out: int
    tx: str
    last_valid_height: int


class Withdraw(BaseModel):
    address: str
    asset: str
    amount: int | None = None


class One(BaseModel):
    value: str


def create_app(signer: Signer | None = None, secret: str | None = None) -> FastAPI:
    cfg = SignerSettings()
    log.setup()
    state: dict[str, Any] = {"signer": signer}
    seen: dict[str, float] = {}
    secret = secret or cfg.secret

    @asynccontextmanager
    async def life(_: FastAPI):
        if state["signer"] is None:
            state["signer"] = Signer(
                cfg.master_key, cfg.db, OwnRpc([u.strip() for u in cfg.rpc_urls.split(",") if u.strip()]), backup_dir=cfg.backup_dir
            )

        async def hourly() -> None:
            while True:
                await asyncio.sleep(3600)
                try:
                    state["signer"].backup()
                except Exception:
                    logging.getLogger("reportintel.signer").exception("the backup of the signer failed")

        task = asyncio.create_task(hourly())
        yield
        task.cancel()

    app = FastAPI(lifespan=life, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def authenticate(request: Request, call_next: Any) -> Any:
        if request.url.path == "/health":
            return await call_next(request)
        ts, nonce, got = (request.headers.get(h, "") for h in ("x-ri-time", "x-ri-nonce", "x-ri-mac"))
        body, t = await request.body(), time.time()
        for k in [k for k, v in seen.items() if v < t - 120]:
            del seen[k]
        if (
            not ts.isdigit()
            or abs(t - int(ts)) > 30
            or not nonce
            or nonce in seen
            or not hmac.compare_digest(mac(secret, ts, nonce, request.url.path, body), got)
        ):
            return JSONResponse({"error": "unauthorised"}, 401)
        seen[nonce] = t
        return await call_next(request)

    @app.exception_handler(AppError)
    async def refused(_: Request, e: AppError) -> JSONResponse:
        return JSONResponse({"error": e.message}, e.status)

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {"ok": True, "halted": state["signer"].halted()}

    @app.post("/create")
    async def create(b: Create) -> dict[str, str]:
        return {"address": state["signer"].create(b.owner, b.message, b.signature)}

    @app.post("/authorise")
    async def authorise(b: Authorise) -> dict[str, bool]:
        state["signer"].authorise(b.mandate, b.signature)
        return {"ok": True}

    @app.post("/revoke")
    async def revoke(b: One) -> dict[str, bool]:
        state["signer"].revoke(b.value)
        return {"ok": True}

    @app.post("/halt")
    async def halt(b: One) -> dict[str, bool]:
        state["signer"].halt(b.value == "on")
        return {"ok": True}

    @app.post("/swap")
    async def swap(b: Swap) -> dict[str, str]:
        return await state["signer"].sign_swap(**b.model_dump())

    @app.post("/release")
    async def release(b: One) -> dict[str, bool]:
        return {"released": await state["signer"].release(b.value)}

    @app.post("/withdraw")
    async def withdraw(b: Withdraw) -> dict[str, Any]:
        return await state["signer"].withdraw(b.address, b.asset, b.amount)

    return app
