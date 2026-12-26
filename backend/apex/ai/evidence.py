"""Evidence packets: the numbered facts, calculations and unknowns that every analysis is built from.

Facts were reported by a provider. Calculations were computed here from reported data. Unknowns are things the
reader might expect but that no source supplied. A language model sees this packet and nothing else.
"""

from dataclasses import dataclass, field
from typing import Any

from ..clock import iso
from ..models import Provenance


def fmt_price(v: float | None) -> str:
    if v is None:
        return "unknown"
    if abs(v) >= 1000:
        return f"${v:,.2f}"
    if abs(v) >= 1:
        return f"${v:,.4f}".rstrip("0").rstrip(".") if abs(v) < 10 else f"${v:,.2f}"
    return f"${v:.4g}" if abs(v) >= 1e-4 else f"${v:.3e}" if v else "$0"


def fmt_big(v: float | None) -> str:
    if v is None:
        return "unknown"
    for size, unit in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(v) >= size:
            return f"${v / size:.2f}{unit}"
    return f"${v:.0f}"


def fmt_pct(v: float | None) -> str:
    return "unknown" if v is None else f"{v:+.2f}%"


@dataclass
class Item:
    id: str
    kind: str
    label: str
    text: str
    value: float | None = None
    source: str = ""
    as_of: float | None = None
    status: str = ""
    subject: str = ""


@dataclass
class Evidence:
    items: list[Item] = field(default_factory=list)
    _count: dict[str, int] = field(default_factory=dict)

    def _add(self, prefix: str, kind: str, **kw: Any) -> str:
        self._count[prefix] = self._count.get(prefix, 0) + 1
        item = Item(id=f"{prefix}{self._count[prefix]}", kind=kind, **kw)
        self.items.append(item)
        return item.id

    def fact(self, label: str, text: str, prov: Provenance | None = None, value: float | None = None, subject: str = "",
             source: str = "", as_of: float | None = None) -> str:
        return self._add("F", "fact", label=label, text=text, value=value, subject=subject, source=prov.source if prov else source,
                         as_of=(prov.as_of or prov.fetched_at) if prov else as_of, status=prov.status if prov else "")

    def calc(self, label: str, text: str, value: float | None = None, basis: str = "", subject: str = "", as_of: float | None = None) -> str:
        return self._add("C", "calculation", label=label, text=text, value=value, subject=subject, source=basis, as_of=as_of)

    def unknown(self, label: str, text: str, subject: str = "") -> str:
        return self._add("U", "unknown", label=label, text=text, subject=subject)

    def of(self, kind: str) -> list[dict[str, Any]]:
        return [vars(i) for i in self.items if i.kind == kind]

    def prompt(self) -> str:
        lines = []
        for title, kind in (("FACTS reported by data providers", "fact"), ("CALCULATIONS made by the application", "calculation"),
                            ("UNKNOWN", "unknown")):
            rows = [i for i in self.items if i.kind == kind]
            if rows:
                lines.append(f"## {title}")
            for i in rows:
                subject = f"{i.subject} " if i.subject else ""
                when = f" ({i.source}, {iso(i.as_of)}{', stale' if i.status == 'stale' else ''})" if i.kind == "fact" and i.as_of else ""
                lines.append(f"[{i.id}] {subject}{i.label}: {i.text}{when}")
        return "\n".join(lines)
