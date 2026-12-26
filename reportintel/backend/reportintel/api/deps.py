import asyncio
import uuid
from collections.abc import Coroutine
from typing import Annotated, Any

from fastapi import Depends, Request

from .. import identity
from ..cache import rate_limit
from ..config import settings
from ..core import Core
from ..db import session
from ..errors import AppError, NotAllowed
from ..models import Customer, WebSession

COOKIE = "__Host-ri" if settings().public_url.startswith("https://") else "ri"


class Signed:
    def __init__(self, customer: Customer, web: WebSession):
        self.customer, self.web = customer, web
        self.id: uuid.UUID = customer.id


def core(request: Request) -> Core:
    return request.app.state.core


async def signed_in(request: Request) -> Signed:
    async with session() as s:
        found = await identity.by_session(s, request.cookies.get(COOKIE))
    if not found:
        raise AppError("Please sign in again. Send /dashboard to the bot.", 401)
    await rate_limit(f"web:{found[0].id}", 240, 60)
    return Signed(*found)


async def admin(me: Annotated[Signed, Depends(signed_in)]) -> Signed:
    # The list of administrators comes from the server's configuration, so a changed row in the database gives no rights.
    if me.customer.telegram_id not in settings().admin_ids:
        raise NotAllowed("Not available.")
    if not me.web.admin_verified:
        raise AppError("Please confirm your second factor.", 403)
    return me


Me = Annotated[Signed, Depends(signed_in)]
Admin = Annotated[Signed, Depends(admin)]
CoreDep = Annotated[Core, Depends(core)]
_running: set[asyncio.Task[Any]] = set()


async def soon(job: Coroutine[Any, Any, Any], wait_s: float = 20) -> Any:
    """Waits a moment for a trade. If the blockchain needs longer, the trade goes on and the result arrives as a live event."""
    task = asyncio.create_task(job)
    _running.add(task)
    task.add_done_callback(_running.discard)
    done, _ = await asyncio.wait({task}, timeout=wait_s)
    return task.result() if done else None


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "?"
