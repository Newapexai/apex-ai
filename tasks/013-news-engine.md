# 013 — News engine

**Status:** done
**Phase:** Intelligence engines
**Depends on:** 005

## Objective

Collect and organise market news.

## Technical requirements

- RSS feeds plus GDELT search
- Headline, source, date, related assets, short summary, relevance
- Duplicate stories grouped

## Files affected

- `backend/apex/news/service.py`
- `backend/apex/news/feeds.py`

## Implementation details

- Canonical URL plus token-set similarity for duplicates; the group shows how many outlets carried it.
- Strip all HTML. Keep only http(s) links.
- Relevance is rule-based and shows the rule that matched.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Summaries are extracts from the feed, not generated text

## Test cases

- Duplicate grouping
- Script tags and `javascript:` links removed
- Ambiguous tickers such as `LINK` need context

## Completion checklist

- [x] Summaries are extracts from the feed, not generated text
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
