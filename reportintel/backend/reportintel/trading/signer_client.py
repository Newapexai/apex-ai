import json
import secrets
import time
from typing import Any

import httpx

from ..config import settings
from ..errors import AppError, Unavailable
from ..signer.app import mac


class SignerClient:
    def __init__(self, transport: Any = None):
        self.http = httpx.AsyncClient(base_url=settings().signer_url, timeout=45, transport=transport)

    async def call(self, path: str, **body: Any) -> dict[str, Any]:
        raw, ts, nonce = json.dumps(body).encode(), str(int(time.time())), secrets.token_hex(16)
        try:
            r = await self.http.post(
                path,
                content=raw,
                headers={
                    "content-type": "application/json",
                    "x-ri-time": ts,
                    "x-ri-nonce": nonce,
                    "x-ri-mac": mac(settings().signer_secret, ts, nonce, path, raw),
                },
            )
        except httpx.HTTPError as e:
            raise Unavailable("The signing service does not answer. No transaction was made.") from e
        if r.status_code >= 400:
            try:
                message = r.json()["error"]
            except (ValueError, KeyError):
                message = "The signing service refused the request."
            raise AppError(message, r.status_code if r.status_code in (400, 403, 404, 503) else 502)
        return r.json()

    async def healthy(self) -> bool:
        try:
            return (await self.http.get("/health", timeout=5)).status_code == 200
        except httpx.HTTPError:
            return False

    async def close(self) -> None:
        await self.http.aclose()
