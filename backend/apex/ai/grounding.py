"""Checks a model's text against the evidence it was given. Numbers and citations that are not in it are reported."""

import re
from typing import Any

from .evidence import Evidence

NUMBER = re.compile(r"(?<![\w.])([-+−]?)\$?(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?(?:e[-+]?\d+)?)\s?(%|trillion|billion|million|thousand|bn|[TBMK])?(?![\w])", re.I)
CITATION = re.compile(r"\[([FCU]\d+(?:\s*[,;]\s*[FCU]\d+)*)\]")
SCALE = {"t": 1e12, "trillion": 1e12, "b": 1e9, "bn": 1e9, "billion": 1e9, "m": 1e6, "million": 1e6, "k": 1e3, "thousand": 1e3}
# Round numbers of ordinary speech and the textbook RSI limits; they carry no claim about the market.
COMMON = {0, 1, 2, 3, 4, 5, 10, 24, 30, 50, 70, 100}


def _numbers(text: str) -> list[tuple[float, float, int, int, bool]]:
    """(value, half of the last printed digit, start, end, is a plain integer)"""
    out = []
    for m in NUMBER.finditer(text):
        digits, unit = m.group(2).replace(",", ""), (m.group(3) or "").lower()
        scale = SCALE.get(unit, 1.0)
        mantissa, _, exponent = digits.lower().partition("e")
        places = len(mantissa.split(".")[1]) if "." in mantissa else 0
        step = 0.5 * 10.0**-places * 10.0 ** int(exponent or 0) * scale
        out.append((float(digits) * scale, step, m.start(), m.end(), places == 0 and not exponent and not unit))
    return out


def check(text: str, evidence: Evidence, question: str = "") -> dict[str, Any]:
    allowed = [abs(i.value) for i in evidence.items if i.value is not None]
    # Citations such as [C12] are not evidence for the number 12.
    for source in (*(f"{i.label} {i.text}" for i in evidence.items), question):
        allowed += [v for v, *_ in _numbers(source)]
    plain = CITATION.sub(lambda m: " " * len(m.group()), text)
    unverified, checked = [], 0
    for value, half, start, end, integer in _numbers(plain):
        if integer and value in COMMON:
            continue
        checked += 1
        if not any(abs(value - a) <= half * 1.02 + a * 1e-9 or (a and abs(value / a - 1) <= 0.002) for a in allowed):
            unverified.append({"text": plain[start:end].strip(), "start": start, "end": end})
    ids = {i.id for i in evidence.items}
    cited = [c.strip() for m in CITATION.finditer(text) for c in re.split(r"[,;]", m.group(1))]
    return {"numbers_checked": checked, "unverified": unverified, "citations": sorted(set(cited) & ids),
            "bad_citations": sorted(set(cited) - ids), "grounded": not unverified and not set(cited) - ids and bool(cited)}
