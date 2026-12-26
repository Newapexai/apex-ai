import asyncio
import logging
from typing import Any

import httpx

from ..config import settings

log = logging.getLogger("reportintel.telegram")


class TelegramError(Exception):
    def __init__(self, code: int, description: str):
        super().__init__(f"{code} {description}")
        self.code, self.description = code, description


class Telegram:
    def __init__(self, transport: Any = None):
        self.base = f"{settings().telegram_url}/bot{settings().telegram_token}/"
        self.http = httpx.AsyncClient(timeout=65, transport=transport)

    async def call(self, method: str, **params: Any) -> Any:
        for attempt in range(4):
            try:
                r = await self.http.post(self.base + method, json={k: v for k, v in params.items() if v is not None})
                d = r.json()
            except (httpx.HTTPError, ValueError) as e:
                if attempt == 3:
                    raise TelegramError(0, type(e).__name__) from None  # the original contains the address with the token
                await asyncio.sleep(1 + attempt)
                continue
            if d.get("ok"):
                return d["result"]
            if d.get("error_code") == 429 and attempt < 3:
                await asyncio.sleep(min(30, int((d.get("parameters") or {}).get("retry_after", 1))) + 0.5)
                continue
            raise TelegramError(int(d.get("error_code", 0)), str(d.get("description", "")))
        raise TelegramError(429, "rate limited")

    @staticmethod
    def keyboard(rows: list[Any] | None) -> dict[str, Any] | None:
        """A button is (label, data). Data that begins with https:// becomes a link."""
        if not rows:
            return None
        return {
            "inline_keyboard": [
                [{"text": t, "url": d} if d.startswith("https://") else {"text": t, "callback_data": d} for t, d in row] for row in rows
            ]
        }

    async def send(self, chat: int, text: str, rows: list[Any] | None = None) -> Any:
        return await self.call(
            "sendMessage",
            chat_id=chat,
            text=text[:4096],
            parse_mode="HTML",
            reply_markup=self.keyboard(rows),
            link_preview_options={"is_disabled": True},
        )

    async def edit(self, chat: int, message: int, text: str, rows: list[Any] | None = None) -> None:
        try:
            await self.call(
                "editMessageText",
                chat_id=chat,
                message_id=message,
                text=text[:4096],
                parse_mode="HTML",
                reply_markup=self.keyboard(rows),
                link_preview_options={"is_disabled": True},
            )
        except TelegramError as e:
            if "not modified" in e.description:
                return
            if e.code != 400:
                raise
            await self.send(chat, text, rows)

    async def close(self) -> None:
        await self.http.aclose()
