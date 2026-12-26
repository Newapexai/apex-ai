from datetime import UTC, datetime


def now() -> datetime:
    """The only source of time, so that tests can move it."""
    return datetime.now(UTC)
