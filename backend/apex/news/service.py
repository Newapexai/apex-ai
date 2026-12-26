"""News: collect feeds, clean, label, group duplicates, search."""

import asyncio
import calendar
import hashlib
import html
import json
import logging
import re
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import feedparser

from ..clock import now, parse_iso
from ..db import Database
from ..market import universe
from ..net.cache import Cache, DataUnavailable, Source
from ..net.client import BadResponse, ProviderClient, ProviderError
from .feeds import ALIASES, FEEDS, MARKET_WORDS, TOPICS

log = logging.getLogger("apex.news")
STOPWORDS = {"the", "a", "an", "as", "to", "of", "in", "on", "for", "and", "is", "are", "at", "by", "with", "after", "its", "it", "from",
             "over", "says", "say", "new", "amid", "that", "this", "be", "has", "have", "will", "why", "how", "what"}
KEEP_DAYS = 30


def clean_text(raw: str | None, limit: int = 0) -> str:
    """Plain text from feed HTML. Scripts and styles are removed with their content."""
    text = re.sub(r"(?is)<(script|style|iframe)\b.*?(</\1\s*>|$)", " ", raw or "")
    text = html.unescape(re.sub(r"<[^>]*>", " ", text))
    text = re.sub(r"<[^>]*>", " ", text)  # markup that was double-escaped
    text = re.sub(r"[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        cut = text[:limit]
        stop = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
        text = cut[:stop + 1] if stop > limit * 0.4 else cut.rsplit(" ", 1)[0] + "…"
    return text


def canonical_url(url: str) -> str | None:
    """Only web links, without tracking parameters."""
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not parts.netloc or "@" in parts.netloc:
        return None
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query) if not re.match(r"(?i)utm_|fbclid|gclid|cmpid|ref$|src$|guccounter", k)])
    return urlunsplit(("https", parts.netloc.lower(), parts.path.rstrip("/") or "/", query, ""))


def title_words(title: str) -> set[str]:
    words = re.findall(r"[a-z0-9$%.]+", title.lower())
    return {re.sub(r"(ing|ed|es|s)$", "", w.strip(".")) or w for w in words if w not in STOPWORDS and len(w) > 1}


def similar(a: set[str], b: set[str]) -> bool:
    """Same story: most of the shorter headline's words appear in the other one."""
    if min(len(a), len(b)) < 4:
        return a == b and bool(a)
    shared = len(a & b)
    return shared / min(len(a), len(b)) >= 0.75 and shared / len(a | b) >= 0.5


_TICKERS = {s: f"crypto:{c}" for s, c in universe.SYMBOL_TO_COIN.items()} | {s: f"stock:{s}" for s in universe.STOCKS} | {
    s: f"etf:{s}" for s in universe.ETFS}
_ALIAS = re.compile(r"(?<![\w-])(" + "|".join(sorted((re.escape(a) for v in ALIASES.values() for a in v), key=len, reverse=True))
                    + r")(?![\w-]|\s*:)",
                    re.I)
_BY_ALIAS = {a: k for k, v in ALIASES.items() for a in v}
_TICKER = re.compile(r"\$([A-Z]{1,8}(?:\.[A-Z])?)\b|\b([A-Z]{2,8})\b(?=\s+" + MARKET_WORDS + r"\b)|\((?:NASDAQ|NYSE|Nasdaq):\s*([A-Z.]{1,6})\)")


def find_assets(text: str) -> list[str]:
    found = dict.fromkeys(_BY_ALIAS[m.group(1).lower()] for m in _ALIAS.finditer(text))
    for m in _TICKER.finditer(text):
        asset = _TICKERS.get(next(g for g in m.groups() if g))
        if asset:
            found[asset] = None
    return list(found)[:8]


def classify(title: str, summary: str, assets: list[str]) -> tuple[list[str], dict[str, str]]:
    """Topics found, and a relevance label with the rule that produced it."""
    text = f"{title}. {summary}".lower()
    hits = []
    for key, (label, level, words) in TOPICS.items():
        word = next((w for w in words if re.search(rf"(?<![\w-]){re.escape(w)}(?![\w-])", text)), None)
        if word:
            hits.append((key, label, level, word, word in title.lower()))
    if not hits:
        return [], {"level": "low", "reason": "No market-moving topic found"}
    rank = {"high": 0, "medium": 1, "low": 2}
    hits.sort(key=lambda h: (rank[h[2]], not h[4]))
    _, label, level, word, in_title = hits[0]
    if level == "high" and not in_title and not assets:
        level = "medium"
    return [h[0] for h in hits], {"level": level, "reason": f"{label}: mentions “{word}”"}


def rejoin(title: str) -> str:
    """GDELT puts spaces around every mark: "$10 , 000 In 2026 . It ( BTC ) Won" -> "$10,000 In 2026. It (BTC) Won"."""
    title = re.sub(r"(\d) ([.,:]) (\d)", r"\1\2\3", title)
    title = re.sub(r"\s+([.,;:!?%)\]])", r"\1", title)
    return re.sub(r"([(\[$])\s+", r"\1", title)


class NewsService:
    def __init__(self, db: Database, cache: Cache, rss: ProviderClient, gdelt: ProviderClient, synthetic: bool = False):
        self.db, self.cache, self.rss, self.gdelt, self.synthetic = db, cache, rss, gdelt, synthetic
        self.health: dict[str, dict[str, Any]] = {}

    def feeds(self) -> list[dict[str, Any]]:
        off = set(self.db.get_setting("feeds_off", []))
        extra = self.db.get_setting("feeds_extra", [])
        return [{**f, "enabled": f["url"] not in off, "custom": f in extra, **self.health.get(f["url"], {"state": "unused"})}
                for f in FEEDS + extra]

    def _parse(self, feed: dict[str, str], body: bytes) -> list[dict[str, Any]]:
        parsed = feedparser.parse(body)
        if not parsed.entries:
            raise BadResponse(f"{feed['name']}: no stories in the feed")
        items = []
        for e in parsed.entries[:60]:
            url, title = canonical_url(e.get("link", "")), clean_text(e.get("title"), 220)
            if not url or not title:
                continue
            stamp = e.get("published_parsed") or e.get("updated_parsed")
            published = float(calendar.timegm(stamp)) if stamp else None
            if published and published > now() + 3600:
                published = None  # a date in the future is a feed error
            summary = clean_text(e.get("summary"), 320)
            items.append({"url": url, "title": title, "summary": "" if summary == title else summary, "source": feed["name"],
                          "category": feed["category"], "published_at": published})
        return items

    def _save(self, items: list[dict[str, Any]]) -> int:
        recent = [(set(json.loads(r["words"])), r["group_id"]) for r in self._recent_titles()]
        added = 0
        for item in items:
            key = hashlib.sha256(item["url"].encode()).hexdigest()[:20]
            if self.db.one("SELECT 1 FROM news WHERE id=?", (key,)):
                continue
            words = title_words(item["title"])
            group = next((g for w, g in recent if similar(words, w)), key)
            recent.append((words, group))
            assets = find_assets(f"{item['title']}. {item['summary']}")
            topics, relevance = classify(item["title"], item["summary"], assets)
            self.db.execute("INSERT INTO news VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (
                key, item["url"], item["title"], item["summary"], item["source"], item["category"], item["published_at"], now(),
                json.dumps(assets), json.dumps(topics), json.dumps(relevance), group))
            added += 1
        return added

    def _recent_titles(self) -> list[dict[str, Any]]:
        rows = self.db.query("SELECT title, group_id FROM news WHERE COALESCE(published_at, fetched_at) > ?", (now() - 3 * 86400,))
        return [{"words": json.dumps(sorted(title_words(r["title"]))), "group_id": r["group_id"]} for r in rows]

    async def refresh(self) -> dict[str, Any]:
        async def one(feed: dict[str, Any]) -> list[dict[str, Any]]:
            try:
                items = self._parse(feed, await self.rss.get_bytes(feed["url"], retries=0))
                self.health[feed["url"]] = {"state": "ok", "last_success": now(), "stories": len(items), "error": None}
                return items
            except ProviderError as exc:
                self.health[feed["url"]] = {**self.health.get(feed["url"], {}), "state": "down", "error": str(exc)}
                return []

        results = await asyncio.gather(*(one(f) for f in self.feeds() if f["enabled"]))
        with self.db.transaction():
            added = self._save([i for items in results for i in items])
            self.db.execute("DELETE FROM news WHERE COALESCE(published_at, fetched_at) < ?", (now() - KEEP_DAYS * 86400,))
        if any(results):
            self.db.set_setting("news_refreshed_at", now())
        return {"added": added, "feeds_ok": sum(bool(r) for r in results), "feeds": len(results)}

    def list(self, category: str | None = None, asset: str | None = None, topic: str | None = None, text: str | None = None,
             relevance: str | None = None, since: float | None = None, limit: int = 60) -> dict[str, Any]:
        where, params = ["1=1"], []
        for clause, value in (("category=?", category), ("assets LIKE ?", f'%"{asset}"%' if asset else None),
                              ("topics LIKE ?", f'%"{topic}"%' if topic else None),
                              ("json_extract(relevance,'$.level')=?", relevance if relevance != "relevant" else None), ("COALESCE(published_at, fetched_at)>?", since)):
            if value:
                where.append(clause)
                params.append(value)
        if relevance == "relevant":  # something market-moving, or a story about a known coin or company
            where.append("(json_extract(relevance,'$.level')!='low' OR assets!='[]')")
        for word in (text or "").split()[:6]:
            where.append("(title LIKE ? ESCAPE '\\' OR summary LIKE ? ESCAPE '\\')")
            escaped = re.sub(r"([\\%_])", r"\\\1", word)
            params += [f"%{escaped}%"] * 2
        sql = f"SELECT * FROM news WHERE {' AND '.join(where)} ORDER BY COALESCE(published_at, fetched_at) DESC LIMIT 600"  # noqa: S608
        groups: dict[str, dict[str, Any]] = {}
        for r in self.db.query(sql, params):
            seen = groups.get(r["group_id"])
            if seen:
                if r["source"] not in [o["source"] for o in seen["also"]] and r["source"] != seen["source"]:
                    seen["also"].append({"source": r["source"], "url": r["url"]})
                continue
            if len(groups) >= limit:
                continue
            groups[r["group_id"]] = {**{k: r[k] for k in ("id", "url", "title", "summary", "source", "category", "published_at", "fetched_at")},
                                     "assets": json.loads(r["assets"]), "topics": json.loads(r["topics"]),
                                     "relevance": json.loads(r["relevance"]), "also": []}
        return {"stories": list(groups.values()), "refreshed_at": self.db.get_setting("news_refreshed_at"), "synthetic": self.synthetic}

    async def search_web(self, query: str) -> dict[str, Any]:
        """GDELT search across world news, for topics the feeds do not cover."""
        words = " ".join(re.findall(r"[\w&.-]+", query))[:80]
        if len(words) < 3:
            return {"stories": [], "provenance": None}

        async def load() -> list[dict[str, Any]]:
            data = await self.gdelt.get_json("/api/v2/doc/doc", {
                "query": f"{words} sourcelang:english", "mode": "ArtList", "format": "json", "maxrecords": 40, "timespan": "3d", "sort": "DateDesc"})
            out = []
            for a in data.get("articles") or []:
                url, title = canonical_url(a.get("url", "")), rejoin(clean_text(a.get("title"), 220))
                if url and title:
                    s = a.get("seendate") or ""
                    out.append({"url": url, "title": title, "source": a.get("domain", ""),
                                "published_at": parse_iso(f"{s[:4]}-{s[4:6]}-{s[6:8]}T{s[9:11]}:{s[11:13]}:{s[13:15]}Z")})
            return out

        try:
            result = await self.cache.fetch(f"gdelt:{words.lower()}", 1800, [Source("GDELT", load)], "News search")
        except DataUnavailable as exc:
            return {"stories": [], "provenance": None, "error": str(exc)}
        kept: list[tuple[set[str], dict[str, Any]]] = []
        for story in result.value:
            w = title_words(story["title"])
            if not any(similar(w, k) for k, _ in kept):
                kept.append((w, story))
        return {"stories": [s for _, s in kept], "provenance": result.provenance}
