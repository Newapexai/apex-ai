CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at REAL NOT NULL);

CREATE TABLE cache (
  key TEXT PRIMARY KEY, value TEXT NOT NULL, source TEXT NOT NULL,
  fetched_at REAL NOT NULL, as_of REAL, note TEXT
);

CREATE TABLE provider_usage (provider TEXT NOT NULL, day TEXT NOT NULL, calls INTEGER NOT NULL, PRIMARY KEY (provider, day));

-- Closed candles only. Series from different sources are kept apart.
CREATE TABLE candles (
  asset_id TEXT NOT NULL, interval TEXT NOT NULL, source TEXT NOT NULL, ts INTEGER NOT NULL,
  open REAL NOT NULL, high REAL NOT NULL, low REAL NOT NULL, close REAL NOT NULL, volume REAL,
  PRIMARY KEY (asset_id, interval, source, ts)
) WITHOUT ROWID;

CREATE TABLE candle_meta (
  asset_id TEXT NOT NULL, interval TEXT NOT NULL, source TEXT NOT NULL,
  covered_from INTEGER NOT NULL, covered_to INTEGER NOT NULL, PRIMARY KEY (asset_id, interval, source)
) WITHOUT ROWID;

CREATE TABLE news (
  id TEXT PRIMARY KEY, url TEXT NOT NULL, title TEXT NOT NULL, summary TEXT NOT NULL, source TEXT NOT NULL,
  category TEXT NOT NULL, published_at REAL, fetched_at REAL NOT NULL, assets TEXT NOT NULL,
  topics TEXT NOT NULL, relevance TEXT NOT NULL, group_id TEXT NOT NULL
);
CREATE INDEX news_published ON news (published_at DESC);
CREATE INDEX news_group ON news (group_id);

CREATE TABLE scan_runs (id INTEGER PRIMARY KEY, started_at REAL NOT NULL, finished_at REAL, scanned INTEGER, note TEXT);
CREATE TABLE scan_results (
  run_id INTEGER NOT NULL REFERENCES scan_runs(id) ON DELETE CASCADE,
  asset_id TEXT NOT NULL, score REAL NOT NULL, direction TEXT NOT NULL, payload TEXT NOT NULL,
  PRIMARY KEY (run_id, asset_id)
);

CREATE TABLE dex_snapshots (
  pair_key TEXT NOT NULL, ts REAL NOT NULL, price REAL, liquidity REAL, volume_24h REAL, volume_1h REAL,
  source TEXT NOT NULL, PRIMARY KEY (pair_key, ts)
) WITHOUT ROWID;

-- Paper trading. Amounts are exact decimals stored as text.
CREATE TABLE paper_accounts (
  id INTEGER PRIMARY KEY, created_at REAL NOT NULL, closed_at REAL,
  starting_cash TEXT NOT NULL, cash TEXT NOT NULL, currency TEXT NOT NULL DEFAULT 'USD'
);
CREATE TABLE paper_orders (
  id INTEGER PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES paper_accounts(id),
  asset_id TEXT NOT NULL, symbol TEXT NOT NULL, side TEXT NOT NULL CHECK (side IN ('buy','sell')),
  type TEXT NOT NULL CHECK (type IN ('market','limit')), quantity TEXT NOT NULL, limit_price TEXT,
  status TEXT NOT NULL CHECK (status IN ('open','filled','cancelled','rejected')),
  strategy TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '', reserved_cash TEXT NOT NULL DEFAULT '0',
  created_at REAL NOT NULL, closed_at REAL
);
CREATE INDEX paper_orders_open ON paper_orders (account_id, status);
CREATE TABLE paper_fills (
  id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL UNIQUE REFERENCES paper_orders(id),
  account_id INTEGER NOT NULL REFERENCES paper_accounts(id), asset_id TEXT NOT NULL, symbol TEXT NOT NULL,
  side TEXT NOT NULL, quantity TEXT NOT NULL, quote_price TEXT NOT NULL, price TEXT NOT NULL,
  fee TEXT NOT NULL, slippage_cost TEXT NOT NULL, realized_pnl TEXT NOT NULL, strategy TEXT NOT NULL,
  quote_source TEXT NOT NULL, quote_as_of REAL, synthetic INTEGER NOT NULL DEFAULT 0, ts REAL NOT NULL
);
CREATE INDEX paper_fills_account ON paper_fills (account_id, ts);
CREATE TABLE paper_equity (
  account_id INTEGER NOT NULL REFERENCES paper_accounts(id), ts REAL NOT NULL,
  equity TEXT NOT NULL, cash TEXT NOT NULL, complete INTEGER NOT NULL DEFAULT 1, PRIMARY KEY (account_id, ts)
) WITHOUT ROWID;

CREATE TABLE backtests (
  id INTEGER PRIMARY KEY, created_at REAL NOT NULL, name TEXT NOT NULL, config TEXT NOT NULL, result TEXT NOT NULL
);

CREATE TABLE conversations (id INTEGER PRIMARY KEY, created_at REAL NOT NULL, title TEXT NOT NULL);
CREATE TABLE messages (
  id INTEGER PRIMARY KEY, conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
  ts REAL NOT NULL, role TEXT NOT NULL, payload TEXT NOT NULL
);

-- Predictions can be added, never changed or removed.
CREATE TABLE predictions (
  id INTEGER PRIMARY KEY, created_at REAL NOT NULL, due_at REAL NOT NULL, author TEXT NOT NULL,
  batch TEXT NOT NULL, asset_id TEXT NOT NULL, symbol TEXT NOT NULL, horizon TEXT NOT NULL,
  direction TEXT NOT NULL CHECK (direction IN ('up','down','flat')), expected_return REAL NOT NULL,
  confidence REAL NOT NULL CHECK (confidence BETWEEN 0 AND 1), flat_band REAL NOT NULL,
  price REAL NOT NULL, price_source TEXT NOT NULL, price_as_of REAL, regime TEXT NOT NULL,
  rationale TEXT NOT NULL, synthetic INTEGER NOT NULL, prev_hash TEXT NOT NULL, hash TEXT NOT NULL UNIQUE
);
CREATE TRIGGER predictions_no_update BEFORE UPDATE ON predictions
BEGIN SELECT RAISE(ABORT, 'predictions are append-only'); END;
CREATE TRIGGER predictions_no_delete BEFORE DELETE ON predictions
BEGIN SELECT RAISE(ABORT, 'predictions are append-only'); END;
CREATE TABLE prediction_outcomes (
  prediction_id INTEGER PRIMARY KEY REFERENCES predictions(id), resolved_at REAL NOT NULL,
  price REAL NOT NULL, price_ts REAL NOT NULL, source TEXT NOT NULL, actual_return REAL NOT NULL,
  actual_direction TEXT NOT NULL, correct INTEGER NOT NULL
);
CREATE TRIGGER outcomes_no_update BEFORE UPDATE ON prediction_outcomes
BEGIN SELECT RAISE(ABORT, 'outcomes are append-only'); END;
CREATE TRIGGER outcomes_no_delete BEFORE DELETE ON prediction_outcomes
BEGIN SELECT RAISE(ABORT, 'outcomes are append-only'); END;

CREATE TABLE watchlists (id INTEGER PRIMARY KEY, name TEXT NOT NULL, position INTEGER NOT NULL, is_favorites INTEGER NOT NULL DEFAULT 0);
CREATE TABLE watchlist_items (
  watchlist_id INTEGER NOT NULL REFERENCES watchlists(id) ON DELETE CASCADE, asset_id TEXT NOT NULL,
  symbol TEXT NOT NULL, name TEXT NOT NULL, position INTEGER NOT NULL, added_at REAL NOT NULL,
  PRIMARY KEY (watchlist_id, asset_id)
);
INSERT INTO watchlists (name, position, is_favorites) VALUES ('Favourites', 0, 1);

CREATE TABLE alerts (
  id INTEGER PRIMARY KEY, created_at REAL NOT NULL, kind TEXT NOT NULL, asset_id TEXT, symbol TEXT,
  threshold REAL, keyword TEXT, repeat INTEGER NOT NULL DEFAULT 0, cooldown_s INTEGER NOT NULL DEFAULT 3600,
  enabled INTEGER NOT NULL DEFAULT 1, last_state INTEGER, last_fired_at REAL, cursor REAL
);
CREATE TABLE alert_events (
  id INTEGER PRIMARY KEY, ts REAL NOT NULL, alert_id INTEGER, kind TEXT NOT NULL, asset_id TEXT,
  title TEXT NOT NULL, body TEXT NOT NULL, link TEXT, read INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX alert_events_ts ON alert_events (ts DESC);

CREATE TABLE push_subscriptions (endpoint TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at REAL NOT NULL, device_id INTEGER);

CREATE TABLE devices (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE, created_at REAL NOT NULL,
  last_seen_at REAL NOT NULL, expires_at REAL NOT NULL
);
