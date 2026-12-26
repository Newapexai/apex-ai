import json

import pytest

from apex.news.service import NewsService, canonical_url, classify, clean_text, find_assets, rejoin, similar, title_words


@pytest.fixture
def news(db, cache, providers):
    return NewsService(db, cache, providers.clients["rss"], providers.clients["gdelt"], synthetic=True)


def test_html_is_removed_completely():
    dirty = "<p>Hello <b>world</b></p><script>alert(1)</script><style>x{}</style>&lt;img src=x onerror=alert(1)&gt; &amp; more"
    assert clean_text(dirty) == "Hello world & more"
    assert clean_text("A" * 50 + ". " + "b " * 200, 100).endswith(".") and len(clean_text("word " * 100, 60)) <= 61
    assert clean_text("<script>never closed") == ""


@pytest.mark.parametrize("url", ["javascript:alert(1)", "data:text/html,x", "ftp://x.com/a", "https://user:pw@evil.com/", "", "//x.com"])
def test_unsafe_links_are_refused(url):
    assert canonical_url(url) is None


def test_tracking_parameters_are_removed():
    assert canonical_url("http://WWW.x.com/a/?utm_source=rss&id=5&fbclid=z") == "https://www.x.com/a?id=5"


def test_duplicates():
    a, b = title_words("Bitcoin holds its range as spot ETF flows turn positive"), title_words("Bitcoin hold range as spot ETF flows turned positive again")
    assert similar(a, b)
    assert not similar(a, title_words("Bitcoin falls as spot ETF outflows hit a record this week"))
    assert not similar(title_words("Bitcoin price today"), title_words("Ethereum price today"))


def test_asset_detection_needs_context_for_ambiguous_tickers():
    assert find_assets("Click the link to sue: near all apps, one coin op") == []
    assert find_assets("LINK token rallies and $SUI jumps") == ["crypto:chainlink", "crypto:sui"]
    assert find_assets("Apple (NASDAQ: AAPL) and Bitcoin climb") == ["stock:AAPL", "crypto:bitcoin"]
    assert find_assets("Pineapple exports and bitcoiners") == []


def test_relevance_names_its_rule():
    topics, level = classify("Protocol hacked for $40M", "", ["crypto:solana"])
    assert topics == ["security"] and level["level"] == "high" and "hacked" in level["reason"]
    assert classify("Ten desk plants for traders", "", [])[1]["level"] == "low"


async def test_refresh_groups_and_filters(news, db):
    first = await news.refresh()
    assert first["added"] > 20 and first["feeds_ok"] == first["feeds"]
    assert (await news.refresh())["added"] == 0, "known stories are not stored twice"
    stories = news.list()["stories"]
    titles = [s["title"] for s in stories]
    assert len(titles) == len(set(titles)) and any(s["also"] for s in stories)
    assert not any("<" in s["summary"] for s in stories)
    assert all("crypto:bitcoin" in s["assets"] for s in news.list(asset="crypto:bitcoin")["stories"])
    assert news.list(text="nvidia record")["stories"] and not news.list(text="100% nothing_like this")["stories"]
    assert all(s["relevance"]["level"] == "high" for s in news.list(relevance="high")["stories"])


async def test_one_dead_feed_does_not_matter(news, sim):
    sim.faults["www.coindesk.com"] = "down"
    result = await news.refresh()
    assert result["feeds_ok"] == result["feeds"] - 1 and result["added"] > 10
    assert next(f for f in news.feeds() if f["name"] == "CoinDesk")["state"] == "down"


def test_gdelt_titles_get_their_punctuation_back():
    assert rejoin("Bitcoin ( BTC ) Nears $50K") == "Bitcoin (BTC) Nears $50K"
    assert rejoin("$10 , 000 Earned Just $37 In 2026 . It Fell 3 . 5 % !") == "$10,000 Earned Just $37 In 2026. It Fell 3.5%!"


async def test_gdelt_search(news):
    found = await news.search_web("bitcoin <script>")
    assert found["stories"] and found["provenance"].source == "GDELT"
    assert (await news.search_web("!!"))["stories"] == []
    json.dumps(found["stories"])
