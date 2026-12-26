"""Time helpers. Everything internal is UTC epoch seconds; ISO strings appear only at the API edge."""

import time
from datetime import UTC, datetime

_shift = 0.0


def now() -> float:
    return time.time() + _shift


def travel(seconds: float) -> None:
    """Move this process's clock forward. Used only by tests; `travel(0)` returns to the present."""
    global _shift
    _shift = _shift + seconds if seconds else 0.0


def iso(ts: float | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_iso(text: str | None) -> float | None:
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=UTC)).timestamp()
