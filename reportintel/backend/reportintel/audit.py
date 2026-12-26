import logging
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from .db import session
from .log import scrub
from .models import Audit, ErrorLog

log = logging.getLogger("reportintel")


def record(s: AsyncSession, actor: str, action: str, customer_id: uuid.UUID | None = None, **detail: Any) -> None:
    s.add(Audit(actor=actor, action=action, customer_id=customer_id, detail=detail))
    log.info(action, extra={"ctx": {"actor": actor, "customer": str(customer_id or ""), **detail}})


async def report_error(component: str, error: BaseException) -> None:
    """Keeps an unexpected error for the admin dashboard. Must never raise itself."""
    log.exception("%s failed", component, exc_info=error)
    try:
        async with session() as s:
            s.add(ErrorLog(component=component, message=scrub(f"{type(error).__name__}: {error}")[:2000]))
    except Exception:
        log.exception("could not store an error")
