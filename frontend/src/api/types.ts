/** `saved`: comes with the phone edition and does not renew itself. */
export type Status = 'live' | 'delayed' | 'cached' | 'stale' | 'saved';
export type Kind = 'crypto' | 'stock' | 'etf' | 'index' | 'dex';
export type Interval = '5m' | '15m' | '1h' | '4h' | '1d' | '1w';
type N = number | null;

export interface Provenance {
  source: string;
  fetched_at: number;
  as_of: N;
  status: Status;
  delay_minutes: number;
  note: string;
  synthetic: boolean;
}
export interface Asset {
  id: string;
  symbol: string;
  name: string;
  kind: Kind;
  image?: string | null;
}
export interface Quote {
  asset_id: string;
  symbol: string;
  name: string;
  kind: Kind;
  price: number;
  change_pct: N;
  volume_24h: N;
  provenance: Provenance;
}
export interface Coin {
  asset_id: string;
  id: string;
  symbol: string;
  name: string;
  image: string | null;
  price: number;
  rank: N;
  market_cap: N;
  fdv: N;
  volume_24h: N;
  change_1h: N;
  change_24h: N;
  change_7d: N;
  change_30d: N;
  high_24h: N;
  low_24h: N;
  ath: N;
  ath_change: N;
  circulating: N;
  total_supply: N;
  max_supply: N;
  sparkline: number[];
  meme: boolean;
}
export interface Stock {
  asset_id: string;
  symbol: string;
  name: string;
  kind: 'stock' | 'etf' | 'index';
  price: number;
  change: N;
  change_pct: N;
  volume: N;
  traded: N;
  sector: string | null;
  sparkline: number[];
}
export interface MarketHours {
  open: boolean;
  reason: string;
  next_open: N;
  closes_at: N;
}
export interface Rows<T> {
  rows: T[];
  provenance: Provenance;
  market?: MarketHours;
}
export interface Value<T> {
  value: T;
  provenance: Provenance;
}
export interface GlobalStats {
  market_cap: N;
  volume_24h: N;
  market_cap_change_24h: N;
  btc_dominance: N;
  eth_dominance: N;
}
export interface TrendingCoin extends Asset {
  rank: N;
  price: N;
  change_24h: N;
}
export interface Sentiment {
  value: number;
  label: string;
  ts: number;
  history: { ts: number; value: number; label: string }[];
}
export interface Mover {
  asset_id: string;
  symbol: string;
  name: string;
  price: number;
  change: number;
  volume_24h?: N;
  volume?: N;
  sparkline: number[];
}
export interface Movers {
  gainers: Mover[];
  losers: Mover[];
  up: number;
  down: number;
  rule: string;
  provenance: Provenance;
}
export interface Volatility {
  rows: { asset: Asset; value?: number; low?: number; high?: number; percentile?: number; provenance?: Provenance; error?: string }[];
}
export interface CoinDetail {
  description: string;
  genesis_date: string | null;
  categories: string[];
  homepage: string | null;
  exchanges: { name: string; pairs: string[]; volume: N; trust: string | null }[];
}
export interface AssetInfo {
  asset: Asset;
  quote: Quote;
  row: (Partial<Coin> & Partial<Omit<Stock, 'kind'>>) | null;
  market: MarketHours | null;
}
export interface Candle {
  ts: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: N;
  closed: boolean;
}
export type Series = (number | null)[];
export interface Candles {
  interval: Interval;
  candles: Candle[];
  indicators: Record<string, Series>;
  vwap_kind: string;
  provenance: Provenance;
}
export interface Level {
  price: number;
  touches: number;
  distance_pct: number;
}
export interface Snapshot {
  bars: number;
  price: number;
  bar_ts: number;
  regime: { trend: string; volatility: string; label: string };
  levels: { support: Level[]; resistance: Level[] };
  [key: string]: unknown;
}
export interface Factor {
  key: string;
  label: string;
  available: boolean;
  strength: number;
  direction: 'up' | 'down' | 'neutral';
  text: string;
  weight: number;
  points: number;
}
export interface Scan {
  score: number;
  max_score: number;
  direction: 'up' | 'down' | 'neutral' | 'mixed';
  price: number;
  change_1d: N;
  factors: Factor[];
}
export interface ScanRow extends Scan {
  asset: Asset;
  source: string;
  score_change: N;
}
export interface ScanRun {
  run_id: number;
  started_at: number;
  finished_at: number;
  scanned: number;
  requested: number;
  breadth: Record<string, number>;
  results: ScanRow[];
  synthetic: boolean;
}
export interface Scanner {
  latest: ScanRun | null;
  progress: { running: boolean; done: number; total: number };
}
export type ScannerConfig = Record<string, { weight: number; threshold: number; label: string; help: string; default: { weight: number; threshold: number } }>;
export interface Analysis {
  asset: Asset;
  snapshot: Snapshot;
  scan: Scan | null;
  provenance: Provenance;
}
export interface Pair {
  key: string;
  network: string;
  dex: string;
  pair_address: string;
  base_address: string;
  base_symbol: string;
  base_name: string;
  quote_symbol: string;
  price: N;
  liquidity: N;
  fdv: N;
  market_cap: N;
  volume_1h: N;
  volume_24h: N;
  change_5m: N;
  change_1h: N;
  change_6h: N;
  change_24h: N;
  buys_1h: N;
  sells_1h: N;
  buys_24h: N;
  sells_24h: N;
  created_at: N;
  url: string | null;
  image: string | null;
  websites: string[];
  socials: string[];
}
export interface Evidence {
  key: string;
  label: string;
  points: number;
  evidence: string;
  direction?: string;
}
export interface Meme {
  pair: Pair;
  risk: number;
  risk_level: 'elevated' | 'high' | 'extreme';
  flags: Evidence[];
  signals: Evidence[];
  activity: number;
  unknown: string[];
  data_quality: string;
  checks: number;
  promoted: boolean;
  holders: { holders: N; top10_pct: N; as_of: N } | null;
  found_by?: string[];
  history?: { ts: number; price: N; liquidity: N; volume_24h: N }[];
  provenance: Provenance;
}
export interface Memes {
  tokens: Meme[];
  sources: { name: string; error: string | null; provenance: Provenance | null }[];
}
export interface Story {
  id: string;
  url: string;
  title: string;
  summary: string;
  source: string;
  category: string;
  published_at: N;
  fetched_at: number;
  assets: string[];
  topics: string[];
  relevance: { level: 'high' | 'medium' | 'low'; reason: string };
  also: { source: string; url: string }[];
}
export interface News {
  stories: Story[];
  refreshed_at: N;
}
export interface Feed {
  name: string;
  url: string;
  category: string;
  enabled: boolean;
  custom: boolean;
  state: string;
  last_success: N;
  stories: number;
  error: string | null;
}
export interface Position {
  asset_id: string;
  symbol: string;
  quantity: string;
  average_cost: number;
  price: number;
  value: number;
  cost: number;
  unrealized: number;
  unrealized_pct: N;
  change_24h: N;
  weight: number;
  strategies: string[];
  provenance: Provenance | null;
}
export interface PaperOrder {
  id: number;
  asset_id: string;
  symbol: string;
  side: 'buy' | 'sell';
  type: 'market' | 'limit';
  quantity: string;
  limit_price: string | null;
  status: string;
  strategy: string;
  note: string;
  created_at: number;
  closed_at: N;
}
export interface Fill {
  id: number;
  asset_id: string;
  symbol: string;
  side: 'buy' | 'sell';
  quantity: string;
  price: string;
  fee: string;
  slippage_cost: string;
  realized_pnl: string;
  strategy: string;
  quote_source: string;
  ts: number;
}
export interface Portfolio {
  opened_at: number;
  starting_cash: number;
  cash: number;
  available_cash: number;
  positions_value: number;
  equity: number;
  realized: number;
  unrealized: number;
  fees: number;
  total_return: number;
  total_return_pct: number;
  day_change: N;
  day_change_pct: N;
  complete: boolean;
  positions: Position[];
  open_orders: PaperOrder[];
}
export interface Performance {
  equity: { ts: number; equity: number; drawdown: number }[];
  max_drawdown: number;
  sharpe: N;
  days: number;
  closed_trades: number;
  win_rate: N;
  profit_factor: N;
  strategies: { strategy: string; fills: number; closed: number; win_rate: N; realized: number; fees: number; best: N; worst: N }[];
}
export interface PaperConfig {
  starting_cash: number;
  fee_crypto_bps: number;
  fee_dex_bps: number;
  fee_stock_bps: number;
  slippage_bps: number;
  size_impact: boolean;
}
export interface OrderInput {
  asset_id: string;
  side: 'buy' | 'sell';
  type: 'market' | 'limit';
  quantity?: string;
  amount?: string;
  limit_price?: string;
  strategy?: string;
  note?: string;
}
export interface Preview {
  symbol: string;
  quantity: string;
  quote: number;
  price: number;
  gross: number;
  fee: number;
  slippage_cost: number;
  slippage_pct: number;
  total: number;
  cash_after: number;
  problem: string;
  waits_for: string | null;
  next_open: N;
  provenance: Provenance;
}
export type Operand =
  | { kind: 'price'; field: 'open' | 'high' | 'low' | 'close' }
  | { kind: 'value'; value: number }
  | { kind: 'indicator'; name: string; params: Record<string, number>; output: string; multiplier: number };
export type Op = 'above' | 'below' | 'crosses_above' | 'crosses_below';
export interface Condition {
  left: Operand;
  op: Op;
  right: Operand;
}
export interface Rules {
  match: 'all' | 'any';
  conditions: Condition[];
}
export interface Strategy {
  name: string;
  entry: Rules;
  exit: Rules;
  stop_loss_pct?: N;
  take_profit_pct?: N;
  trailing_stop_pct?: N;
  max_bars?: N;
}
export interface Catalogue {
  indicators: { name: string; label: string; outputs: string[]; params: { name: string; default: number; min: number; max: number }[] }[];
  presets: { key: string; description: string; strategy: Strategy }[];
}
export interface Metrics {
  final: number;
  total_return: number;
  annual_return: N;
  max_drawdown: number;
  volatility: N;
  sharpe: N;
  sortino: N;
  trades: number;
  win_rate: N;
  average_return: N;
  average_win: N;
  average_loss: N;
  profit_factor: N;
  average_bars: N;
  exposure: N;
}
export interface Trade {
  asset_id: string;
  entry_ts: number;
  entry_price: number;
  signal_ts: number;
  exit_ts: number;
  exit_price: number;
  pnl: number;
  return_pct: number;
  bars: number;
  reason: string;
}
export interface BacktestConfig {
  strategy: Strategy;
  assets: string[];
  interval: Interval;
  start: number;
  end: N;
  starting_cash: number;
  fee_bps: number;
  slippage_bps: number;
  position_pct: number;
  max_positions: number;
}
export interface Backtest {
  id: number;
  created_at: number;
  name: string;
  config: BacktestConfig;
  result: {
    metrics: Metrics;
    benchmark_metrics: Metrics;
    halves: { label: string; strategy: number; benchmark: number }[];
    trades: Trade[];
    open_at_end: number;
    curve: { ts: number; equity: number; benchmark: number; drawdown: number; benchmark_drawdown: number }[];
    sources: { asset_id: string; symbol: string; name: string; source: string; note: string; bars: number; from: number; to: number }[];
    warnings: string[];
    synthetic: boolean;
  };
}
export interface BacktestSummary {
  id: number;
  created_at: number;
  name: string;
  assets: string[];
  interval: Interval;
  metrics: Metrics;
}
export interface Score {
  resolved: number;
  accuracy?: number;
  accuracy_low?: number;
  accuracy_high?: number;
  error?: number;
  error_no_change?: number;
  skill?: N;
  brier?: number;
  enough?: boolean;
  calibration?: { from: number; to: number; n: number; said: number; was: number }[];
}
export interface LabAuthor extends Score {
  author: string;
  is_ai: boolean;
  total: number;
  by: Record<'asset' | 'horizon' | 'regime', (Score & { key: string })[]>;
}
export interface LabAuto {
  enabled: boolean;
  use_ai: boolean;
  horizons: Horizon[];
  assets: string[];
}
export interface Lab {
  authors: LabAuthor[];
  pending: number;
  integrity: { ok: boolean; checked: number; broken_at: N };
  auto: LabAuto;
}
export type Horizon = '24h' | '7d' | '30d';
export interface Prediction {
  id: number;
  created_at: number;
  due_at: number;
  author: string;
  asset_id: string;
  symbol: string;
  horizon: Horizon;
  direction: 'up' | 'down' | 'flat';
  expected_return: number;
  confidence: number;
  flat_band: number;
  price: number;
  price_source: string;
  regime: string;
  rationale: string;
  hash: string;
  resolved_at: N;
  actual_price: N;
  actual_return: N;
  actual_direction: string | null;
  correct: N;
}
export interface Watchlist {
  id: number;
  name: string;
  is_favorites: number;
  items: { asset_id: string; symbol: string; name: string }[];
}
export type AlertKind = 'price_above' | 'price_below' | 'change_24h' | 'volume_ratio' | 'volatility' | 'news' | 'scanner_score';
export interface Alert {
  id: number;
  created_at: number;
  kind: AlertKind;
  label: string;
  asset_id: string | null;
  symbol: string | null;
  threshold: N;
  keyword: string | null;
  repeat: number;
  cooldown_s: number;
  enabled: number;
  last_fired_at: N;
  already_true?: boolean;
}
export interface AlertEvent {
  id: number;
  ts: number;
  kind: AlertKind;
  title: string;
  body: string;
  link: string;
  read: number;
}
export interface Alerts {
  alerts: Alert[];
  events: AlertEvent[];
  unread: number;
}
export interface Item {
  id: string;
  kind: 'fact' | 'calculation' | 'unknown';
  label: string;
  text: string;
  source: string;
  as_of: N;
  status: string;
  subject: string;
}
export interface Report {
  intent: string;
  assets: Asset[];
  headline: string;
  facts: Item[];
  calculations: Item[];
  readings: { text: string; basis: string[] }[];
  unknown: Item[];
  generated_at: number;
  synthetic: boolean;
}
export interface AiAnswer {
  text: string;
  model: string;
  stopped: string;
  generated_at: number;
  check: { numbers_checked: number; unverified: { text: string; start: number; end: number }[]; citations: string[]; bad_citations: string[]; grounded: boolean };
}
export type AskEvent =
  | { type: 'report'; conversation_id: number; message_id: number; report: Report }
  | { type: 'delta'; text: string }
  | { type: 'done'; ai: AiAnswer | null; reason: string }
  | { type: 'error'; conversation_id: number; message: string };
export interface Conversation {
  id: number;
  created_at: number;
  title: string;
  messages: number;
}
export interface AiStatus {
  enabled: boolean;
  available: boolean;
  model: string | null;
  models: { name: string; size_gb: number; parameters: string | null }[];
  memory_gb: number;
  recommended: { model: string; download_gb: number };
  error: string | null;
}
export interface ProviderHealth {
  name: string;
  label: string;
  state: 'ok' | 'unused' | 'needs_key' | 'limited' | 'failing' | 'down' | string;
  used_for: string;
  needs_key: boolean;
  has_key: boolean;
  last_success: N;
  last_error: string | null;
  last_error_at: N;
  latency_ms: N;
  calls_today: number;
  per_minute: number;
  per_day: N;
  retry_in_s: N;
}
export interface Job {
  name: string;
  label: string;
  interval_s: number;
  last_run: N;
  last_ok: N;
  last_error: string | null;
}
export interface SystemStatus {
  version: string;
  mode: 'live' | 'simulated';
  synthetic: boolean;
  market: MarketHours;
  providers: ProviderHealth[];
  jobs: Job[];
  ai: AiStatus;
  local: boolean;
  unread_alerts: number;
  online: boolean;
  /** Phone edition only: when the saved data was collected, and whether anything is live. */
  phone?: { saved_at: number; live: boolean; blocked: boolean; keeps: boolean; copy: 'waiting' | 'on' | 'off' };
}
export interface UiSettings {
  tone: 'charcoal' | 'graphite' | 'black';
  direction: 'green-red' | 'blue-orange' | 'red-green';
  density: 'compact' | 'comfortable';
  motion: boolean;
  analyst_open: boolean;
  nav_open: boolean;
  activity_open: boolean;
}
export interface WidgetState {
  id: string;
  size: 's' | 'm' | 'l';
  visible: boolean;
}
export interface Settings {
  ui: UiSettings;
  intervals: Record<string, { value: number; default: number; min: number; max: number }>;
  layouts: { desktop?: WidgetState[]; mobile?: WidgetState[] };
}
export interface Device {
  id: number;
  name: string;
  created_at: number;
  last_seen_at: number;
  expires_at: number;
}
