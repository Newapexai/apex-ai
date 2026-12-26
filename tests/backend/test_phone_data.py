"""The unattended collection must never lose data that is already there, and never make old data look new."""

import importlib.util
import json
import time
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("phone_data", Path(__file__).resolve().parents[2] / "scripts" / "phone_data.py")
phone_data = importlib.util.module_from_spec(spec)
spec.loader.exec_module(phone_data)


def table(source="Yahoo Finance", age=0, **prices):
    return {"rows": [{"symbol": s, "price": p, "as_of": 1} for s, p in prices.items()], "provenance": {"source": source, "fetched_at": time.time() - age}}


def test_a_table_that_fails_comes_from_the_last_collection():
    old = table(AAPL=1)
    assert phone_data.complete("stocks", None, old) is old


def test_nothing_is_invented_without_any_collection():
    with pytest.raises(SystemExit):
        phone_data.complete("stocks", None, None)


def test_missing_rows_are_filled_with_the_older_ones():
    new = phone_data.complete("stocks", table(AAPL=2, MSFT=None), table(AAPL=1, MSFT=5, NVDA=7))
    assert {r["symbol"]: r["price"] for r in new["rows"]} == {"AAPL": 2, "MSFT": 5, "NVDA": 7}


def test_the_reserve_table_does_not_replace_a_recent_full_one():
    full, reserve = table("CoinGecko", 3600, BTC=1), table("CoinPaprika", 0, BTC=2)
    assert phone_data.complete("crypto", reserve, full) is full
    assert phone_data.complete("crypto", reserve, table("CoinGecko", 90000, BTC=1)) is reserve


def test_reads_the_histories_of_the_last_collection(tmp_path):
    (tmp_path / "d03.json").write_text(json.dumps({"stock:AAPL": {"1d": {"bars": [1]}}}))
    (tmp_path / "h07.json").write_text(json.dumps({"stock:AAPL": {"1h": {"bars": [2]}}}))
    (tmp_path / "h08.json").write_text("cut off {")
    assert phone_data.Previous(tmp_path).histories == {"stock:AAPL": {"1d": {"bars": [1]}, "1h": {"bars": [2]}}}
    assert phone_data.Previous(None).histories == {} == phone_data.Previous(tmp_path / "none").tables


def test_reading_histories_stops_at_the_time_limit(tmp_path):
    assert "no time left" in phone_data.history(None, tmp_path, time.time() - 1, "stock:AAPL", "1d", 30)
