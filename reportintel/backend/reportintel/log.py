"""Structured JSON logs. Secrets are masked before a line is written."""

import json
import logging
import re
import sys
import traceback

_SECRET = re.compile(r"(bot\d+:[\w-]{20,}|sk_(?:live|test)_\w+|whsec_\w+|RI-[A-Z]+(?:-[0-9A-Z]{5}){5}|api-key=[\w-]+)", re.I)


def scrub(text: str) -> str:
    return _SECRET.sub("[secret]", text)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line = {"ts": self.formatTime(record), "level": record.levelname, "logger": record.name, "msg": record.getMessage()}
        line.update(getattr(record, "ctx", {}))
        if record.exc_info:
            line["trace"] = "".join(traceback.format_exception(*record.exc_info))[-4000:]
        return scrub(json.dumps(line, default=str))


def setup(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=level, handlers=[handler], force=True)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # its lines contain full URLs
