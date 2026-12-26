/** Market data for the phone: live from the source where possible, otherwise the saved data, each with its origin and age. */
import type { Asset, Candle, Coin, CoinDetail, GlobalStats, Interval, Kind, Pair, Provenance, Quote, Rows, Sentiment, Stock, TrendingCoin, Value } from '@/api/types';
import { lastSettled, marketStatus } from './hours';
import { cached, Fault, get, net, now, peek, unavailable } from './net';
import rules from './rules.json';
import { history, recent, saved, savedMemes, tables, type Bars } from './saved';

export const STEP: Record<Interval, number> = { '5m': 300, '15m': 900, '1h': 3600, '4h': 14400, '1d': 86400, '1w': 604800 };
const DAY = 86400;
const CRYPTO = rules.crypto as unknown as Record<string, [string, string]>;
const STOCKS = rules.stocks as unknown as Record<string, [string, string]>;
const ETFS = rules.etfs as Record<string, string>;
const INDICES = rules.indices as Record<string, string>;
const STABLE = new Set(rules.stablecoins);
const MISMATCH = 0.05;

export type Row = Coin & { price_source?: string; price_as_of?: number };
export const prov = (source: string, fetched_at: number, part: Partial<Provenance> = {}): Provenance => ({ source, fetched_at, as_of: null, status: 'live', delay_minutes: 0, note: '', synthetic: false, ...part });
const from = (source: string, k: { at: number; stale: boolean }, as_of: number | null = null) => prov(source, k.at, { status: k.stale ? 'stale' : 'live', as_of });

/** "Now" for calculations. With saved data only, it is the moment when that data was saved. */
export const clock = async (): Promise<number> => (net.live ? now() : (await tables()).made_at);

const SHAPE: Record<Kind, RegExp> = { crypto: /^[a-z0-9._-]{1,100}$/, stock: /^[A-Z][A-Z0-9.]{0,9}$/, etf: /^[A-Z][A-Z0-9.]{0,9}$/, index: /^\^[A-Z0-9]{1,10}$/, dex: /^[a-z0-9_-]{1,40}:[A-Za-z0-9_:-]{8,120}$/ };
export function split(id: string): [Kind, string] {
  const at = id.indexOf(':');
  const kind = id.slice(0, at) as Kind;
  const ref = id.slice(at + 1);
  if (!SHAPE[kind]?.test(ref)) throw new Fault(404, `'${id.slice(0, 80)}' is not a valid asset id`);
  return [kind, ref];
}
const n = (x: unknown): number | null => {
  const v = x === null || x === undefined || x === '' || typeof x === 'boolean' ? NaN : Number(x);
  return Number.isFinite(v) ? v : null;
};
const positive = (x: unknown) => {
  const v = n(x);
  return v && v > 0 ? v : null;
};

/* ---- crypto tables ---- */
function coin(r: any): Row | null {
  const price = positive(r.current_price);
  if (!price) return null;
  const spark = ((r.sparkline_in_7d?.price ?? []) as number[]).filter((x) => Number.isFinite(x));
  const every = Math.max(1, Math.floor(spark.length / 42));
  return {
    asset_id: `crypto:${r.id}`, id: r.id, symbol: String(r.symbol).toUpperCase(), name: r.name, image: r.image ?? null, price, rank: n(r.market_cap_rank), market_cap: positive(r.market_cap), fdv: n(r.fully_diluted_valuation),
    volume_24h: n(r.total_volume), change_1h: n(r.price_change_percentage_1h_in_currency), change_24h: n(r.price_change_percentage_24h), change_7d: n(r.price_change_percentage_7d_in_currency),
    change_30d: n(r.price_change_percentage_30d_in_currency), high_24h: n(r.high_24h), low_24h: n(r.low_24h), ath: n(r.ath), ath_change: n(r.ath_change_percentage), circulating: n(r.circulating_supply),
    total_supply: n(r.total_supply), max_supply: n(r.max_supply), sparkline: spark.filter((_, i) => i % every === 0), meme: rules.memes.includes(r.id),
  };
}
const TABLE = 'vs_currency=usd&order=market_cap_desc&sparkline=true&price_change_percentage=1h,24h,7d,30d';

/** CoinPaprika uses other ids, so only coins that surely match the saved table are taken, with their changes and totals renewed. */
async function paprika(): Promise<Row[]> {
  const known = new Map((await tables()).crypto.rows.map((r) => [r.symbol, r]));
  const used = new Set<string>();
  const out: Row[] = [];
  for (const r of (await get('coinpaprika', '/tickers?quotes=USD&limit=500')) as any[]) {
    const q = r.quotes?.USD ?? {};
    const old = known.get(String(r.symbol).toUpperCase());
    const price = positive(q.price);
    if (!price || !old || used.has(old.id) || old.name.split(' ')[0]!.toLowerCase() !== String(r.name).split(' ')[0]!.toLowerCase()) continue;
    used.add(old.id);
    out.push({
      ...old, price, rank: n(r.rank), market_cap: positive(q.market_cap), fdv: null, volume_24h: n(q.volume_24h), change_1h: n(q.percent_change_1h), change_24h: n(q.percent_change_24h), change_7d: n(q.percent_change_7d),
      change_30d: n(q.percent_change_30d), high_24h: null, low_24h: null, ath: n(q.ath_price), ath_change: n(q.percent_from_price_ath), circulating: null, sparkline: [],
    });
  }
  if (!out.length) throw new Fault(503, 'CoinPaprika: no matching coins');
  return out;
}
type Tick = { price: number; change: number | null };
const ticks = () =>
  cached('ticks', 30, async () => {
    const out = new Map<string, Tick>();
    for (const r of (await get('binance', '/api/v3/ticker/24hr?type=FULL')) as any[]) {
      const price = positive(r.lastPrice);
      // A delisted pair stays in the list with its last price frozen.
      if (r.symbol.endsWith('USDT') && price && r.closeTime / 1000 > now() - 3600) out.set(r.symbol.slice(0, -4), { price, change: n(r.priceChangePercent) });
    }
    return out;
  });

export async function crypto(): Promise<Rows<Row>> {
  if (net.live) {
    try {
      const reasons: string[] = [];
      const table = await cached('crypto', 120, async () => {
        for (const [source, load] of [['CoinGecko', async () => ((await get('coingecko', `/coins/markets?${TABLE}&per_page=250&page=1`)) as any[]).map(coin).filter((r) => r !== null)], ['CoinPaprika', paprika]] as const)
          try {
            return { source, rows: await load() };
          } catch (e) {
            reasons.push((e as Error).message);
          }
        throw unavailable('Crypto market table', reasons);
      });
      const live = await ticks().catch(() => null);
      const rows = table.value.rows.map((r): Row => {
        const t = live && !live.stale && live.at >= table.at - 5 ? live.value.get(r.symbol) : undefined;
        // The same ticker can belong to another coin, so the prices have to agree.
        return t && Math.abs(t.price / r.price - 1) < MISMATCH ? { ...r, price: t.price, change_24h: t.change, price_source: 'Binance', price_as_of: live!.at } : { ...r, price_source: table.value.source, price_as_of: table.at };
      });
      return { rows, provenance: from(table.value.source, table) };
    } catch {
      /* the saved table below */
    }
  }
  const t = (await tables()).crypto;
  return { rows: t.rows.map((r) => ({ ...r, asset_id: `crypto:${r.id}`, meme: rules.memes.includes(r.id), image: net.live ? r.image : null })), provenance: saved(t.provenance) };
}
async function value<T>(key: string, ttl: number, load: () => Promise<{ source: string; value: T; as_of?: number }>, backup: () => Promise<Value<T>>): Promise<Value<T>> {
  if (net.live)
    try {
      const k = await cached(key, ttl, load);
      return { value: k.value.value, provenance: from(k.value.source, k, k.value.as_of ?? null) };
    } catch {
      /* the saved value below */
    }
  const s = await backup();
  return { value: s.value, provenance: saved(s.provenance) };
}
export const totals = () =>
  value<GlobalStats>('global', 600, async () => {
    const d = await get('coinpaprika', '/global');
    return { source: 'CoinPaprika', value: { market_cap: n(d.market_cap_usd), volume_24h: n(d.volume_24h_usd), market_cap_change_24h: n(d.market_cap_change_24h), btc_dominance: n(d.bitcoin_dominance_percentage), eth_dominance: null } };
  }, async () => (await tables()).global);
export const trending = () =>
  value<TrendingCoin[]>('trending', 900, async () => ({
    source: 'CoinGecko',
    value: ((await get('coingecko', '/search/trending')).coins as any[]).map(({ item: i }) => ({ id: `crypto:${i.id}`, symbol: String(i.symbol).toUpperCase(), name: i.name, kind: 'crypto' as const, image: i.small ?? null, rank: n(i.market_cap_rank), price: positive(i.data?.price), change_24h: n(i.data?.price_change_percentage_24h?.usd) })),
  }), async () => {
    const t = (await tables()).trending;
    return { ...t, value: t.value.map((c) => ({ ...c, image: net.live ? c.image : null })) };
  });
export const sentiment = () =>
  value<Sentiment>('sentiment', 3600, async () => {
    const points = ((await get('feargreed', '/fng/?limit=30')).data as any[]).map((r) => ({ ts: Number(r.timestamp), value: Number(r.value), label: String(r.value_classification) }));
    if (!points.length || !points.every((p) => p.value >= 0 && p.value <= 100)) throw new Fault(503, 'alternative.me: unexpected answer');
    return { source: 'alternative.me', as_of: points[0]!.ts, value: { ...points[0]!, history: [...points].reverse() } };
  }, async () => (await tables()).sentiment);

export async function detail(id: string): Promise<Value<CoinDetail>> {
  if (!net.live) throw new Fault(503, 'The description of a coin needs a live connection');
  const k = await cached(`detail:${id}`, 6 * 3600, async (): Promise<CoinDetail> => {
    const d = await get('coingecko', `/coins/${encodeURIComponent(id)}?localization=false&tickers=true&community_data=false&developer_data=false`);
    const places = new Map<string, CoinDetail['exchanges'][number]>();
    for (const t of (d.tickers ?? []) as any[]) {
      if (t.is_anomaly || t.is_stale) continue;
      const p = places.get(t.market.name) ?? { name: t.market.name, pairs: [], volume: 0, trust: t.trust_score ?? null } as CoinDetail['exchanges'][number];
      p.pairs.push(`${String(t.base ?? '').slice(0, 12)}/${String(t.target ?? '').slice(0, 12)}`);
      p.volume = (p.volume ?? 0) + (n(t.converted_volume?.usd) ?? 0);
      places.set(p.name, p);
    }
    return {
      description: String(d.description?.en ?? '').replace(/<[^>]+>/g, '').trim().slice(0, 900), genesis_date: d.genesis_date ?? null, categories: (d.categories ?? []).filter(Boolean).slice(0, 6),
      homepage: ((d.links?.homepage ?? []) as string[]).find((u) => u.startsWith('https://')) ?? null, exchanges: [...places.values()].sort((a, b) => (b.volume ?? 0) - (a.volume ?? 0)).slice(0, 10),
    };
  });
  return { value: k.value, provenance: from('CoinGecko', k) };
}
async function coinRow(id: string): Promise<{ row: Row; provenance: Provenance }> {
  const t = await crypto();
  const row = t.rows.find((r) => r.id === id);
  if (row) return { row, provenance: t.provenance };
  if (!net.live) throw new Fault(404, `'${id}' is not among the saved coins`);
  const k = await cached(`coin:${id}`, 120, async () => {
    const found = ((await get('coingecko', `/coins/markets?${TABLE}&ids=${encodeURIComponent(id)}`)) as any[]).map(coin)[0];
    if (!found) throw new Fault(404, `No source knows '${id}'`);
    return found;
  });
  return { row: { ...k.value, price_source: 'CoinGecko', price_as_of: k.at }, provenance: from('CoinGecko', k) };
}
/** Stablecoins. New ones appear all the time, so the name and a flat price count too. */
export const pegged = (r: Row): boolean => STABLE.has(r.symbol) || r.symbol.includes('USD') || r.symbol.startsWith('EUR') || (Math.abs(r.price - 1) < 0.02 && Math.abs(r.change_7d ?? 0) < 0.5);

/* ---- stock tables: no free source lets a phone read them directly, so they always come from the saved data ---- */
export async function stocks(kind: 'stocks' | 'etfs' | 'indices'): Promise<Rows<Stock & { as_of: number | null }>> {
  const t = (await tables())[kind];
  return { rows: t.rows, provenance: saved(t.provenance), market: marketStatus() };
}
const TABLE_OF = { stock: 'stocks', etf: 'etfs', index: 'indices' } as const;

/* ---- identity ---- */
export async function asset(id: string): Promise<Asset> {
  const [kind, ref] = split(id);
  if (kind === 'dex') {
    const { pair } = await dexPair(id);
    return { id, symbol: pair.base_symbol, name: pair.base_name, kind, image: net.live ? pair.image : null };
  }
  if (kind === 'crypto') {
    const { row } = await coinRow(ref);
    return { id, symbol: CRYPTO[ref]?.[0] ?? row.symbol, name: CRYPTO[ref]?.[1] ?? row.name, kind, image: row.image };
  }
  const name = kind === 'stock' ? STOCKS[ref]?.[0] : kind === 'etf' ? ETFS[ref] : INDICES[ref];
  if (!name) throw new Fault(404, `${ref} is not among the companies and funds of this app`);
  return { id, symbol: ref, name, kind, image: null };
}
export async function search(query: string): Promise<Asset[]> {
  const q = query.trim().toLowerCase();
  if (!q) return [];
  const pool = new Map<string, Asset & { rank: number; size: number }>();
  const add = (id: string, symbol: string, name: string, size: number, image: string | null = null) => {
    const s = symbol.toLowerCase();
    const m = name.toLowerCase();
    const rank = s === q ? 100 : s.startsWith(q) ? 80 : m.startsWith(q) ? 70 : m.includes(q) ? 40 : 0;
    if (rank && !pool.has(id)) pool.set(id, { id, symbol, name, kind: split(id)[0], image, rank, size });
  };
  for (const r of (await crypto()).rows) add(`crypto:${r.id}`, r.symbol, r.name, r.market_cap ?? 0, r.image);
  Object.entries(STOCKS).forEach(([s, [name]], i) => add(`stock:${s}`, s, name, 1e12 / (i + 1)));
  for (const [s, name] of Object.entries(ETFS)) add(`etf:${s}`, s, name, 1e12);
  for (const [s, name] of Object.entries(INDICES)) add(`index:${s}`, s, name, 1e13);
  const found: Asset[] = [...pool.values()].sort((a, b) => b.rank - a.rank || b.size - a.size).slice(0, 20).map(({ rank: _, size: __, ...a }) => a);
  if (found.length < 5 && q.length >= 2 && net.live)
    try {
      const k = await cached(`search:${q.slice(0, 40)}`, DAY, async () => ((await get('coingecko', `/search?query=${encodeURIComponent(q.slice(0, 40))}`)).coins as any[]).slice(0, 15).map((c): Asset => ({ id: `crypto:${c.id}`, symbol: String(c.symbol).toUpperCase(), name: c.name, kind: 'crypto', image: c.thumb ?? null })));
      found.push(...k.value.filter((c) => !pool.has(c.id)));
    } catch {
      /* the known assets are enough */
    }
  return found.slice(0, 20);
}

/* ---- quotes ---- */
export async function quote(id: string): Promise<Quote> {
  const [kind, ref] = split(id);
  const base = { asset_id: id, kind };
  if (kind === 'crypto') {
    const { row, provenance } = await coinRow(ref);
    const p = row.price_source === 'Binance' ? { ...prov('Binance', row.price_as_of!), status: provenance.status, note: provenance.status === 'saved' ? provenance.note : '' } : provenance;
    return { ...base, symbol: row.symbol, name: row.name, price: row.price, change_pct: row.change_24h, volume_24h: row.volume_24h, provenance: p };
  }
  if (kind === 'dex') {
    const { pair, provenance } = await dexPair(id);
    if (!pair.price) throw unavailable(pair.base_symbol, ['no price for this pool']);
    return { ...base, symbol: pair.base_symbol, name: pair.base_name, price: pair.price, change_pct: pair.change_24h, volume_24h: pair.volume_24h, provenance };
  }
  const t = await stocks(TABLE_OF[kind]);
  const row = t.rows.find((r) => r.symbol === ref);
  if (!row) throw new Fault(404, `${ref} is not among the companies and funds of this app`);
  return { ...base, symbol: ref, name: row.name, price: row.price, change_pct: row.change_pct, volume_24h: row.volume, provenance: { ...t.provenance, as_of: row.as_of } };
}

/* ---- DEX tokens ---- */
const https = (list: unknown[]): string[] => list.filter((u): u is string => typeof u === 'string' && u.startsWith('https://')).slice(0, 5);
export type Pool = Pair & { boosts?: number };
export function screener(p: any): Pool | null {
  try {
    const t = p.txns ?? {};
    return {
      key: `dex:${p.chainId}:${p.pairAddress}`, network: p.chainId, dex: p.dexId ?? 'unknown', pair_address: p.pairAddress, base_address: p.baseToken.address, base_symbol: String(p.baseToken.symbol || '?').slice(0, 24),
      base_name: String(p.baseToken.name || '?').slice(0, 80), quote_symbol: String(p.quoteToken?.symbol || '?').slice(0, 24), price: n(p.priceUsd), liquidity: n(p.liquidity?.usd), fdv: n(p.fdv), market_cap: n(p.marketCap),
      volume_1h: n(p.volume?.h1), volume_24h: n(p.volume?.h24), change_5m: n(p.priceChange?.m5), change_1h: n(p.priceChange?.h1), change_6h: n(p.priceChange?.h6), change_24h: n(p.priceChange?.h24),
      buys_1h: n(t.h1?.buys), sells_1h: n(t.h1?.sells), buys_24h: n(t.h24?.buys), sells_24h: n(t.h24?.sells), created_at: p.pairCreatedAt ? p.pairCreatedAt / 1000 : null, url: https([p.url])[0] ?? null,
      image: https([p.info?.imageUrl])[0] ?? null, websites: https((p.info?.websites ?? []).map((w: any) => w.url)), socials: https((p.info?.socials ?? []).map((w: any) => w.url)), boosts: n(p.boosts?.active) ?? 0,
    };
  } catch {
    return null; // one malformed entry must not hide the others
  }
}
export async function dexPair(id: string): Promise<{ pair: Pool; provenance: Provenance }> {
  const [, ref] = split(id);
  const at = ref.indexOf(':');
  if (net.live)
    try {
      const k = await cached(`pair:${ref}`, 30, async () => {
        const found = ((await get('dexscreener', `/latest/dex/pairs/${ref.slice(0, at)}/${ref.slice(at + 1)}`)).pairs ?? []).map(screener)[0] as Pool | null | undefined;
        if (!found) throw new Fault(404, 'DexScreener does not know this pool');
        return found;
      });
      return { pair: k.value, provenance: from('DexScreener', k) };
    } catch {
      /* the token list or the saved tokens below */
    }
  const s = (await savedMemes()).tokens.find((t) => t.pair.key === id);
  if (!s) throw unavailable('This token', ['it is not among the saved tokens, and there is no live connection']);
  return { pair: s.pair, provenance: saved(s.provenance) };
}

/* ---- price history ---- */
export interface History {
  candles: Candle[];
  provenance: Provenance;
}
const TO_GT: Record<string, string> = { ethereum: 'eth', polygon: 'polygon_pos', avalanche: 'avax', sui: 'sui-network' };
const bar = (ts: number, o: unknown, h: unknown, l: unknown, c: unknown, v: unknown, closed: boolean): Candle => ({ ts, open: Number(o), high: Number(h), low: Number(l), close: Number(c), volume: n(v), closed });
/** Sorted, without duplicates and without impossible bars. */
function tidy(list: Candle[]): Candle[] {
  const good = new Map<number, Candle>();
  for (const c of list) {
    if (![c.open, c.high, c.low, c.close].every((x) => Number.isFinite(x) && x > 0)) continue;
    if (c.high < Math.max(c.open, c.close, c.low) * (1 - 1e-9) || c.low > Math.min(c.open, c.close) * (1 + 1e-9)) continue;
    good.set(c.ts, c);
  }
  return [...good.values()].sort((a, b) => a.ts - b.ts);
}
/** Longer bars out of shorter ones. `starts` tells whether a bar begins a new one, `step` how long the new one lasts. */
function merge(list: Candle[], starts: (c: Candle, first: Candle, size: number) => boolean, begin: (ts: number) => number, step: number, at: number): Candle[] {
  const out: Candle[] = [];
  let first: Candle | undefined;
  let size = 0;
  for (const c of list) {
    const w = out[out.length - 1];
    if (!w || !first || starts(c, first, size)) {
      first = c;
      size = 1;
      out.push({ ...c, ts: begin(c.ts), closed: begin(c.ts) + step <= at });
      continue;
    }
    size += 1;
    w.high = Math.max(w.high, c.high);
    w.low = Math.min(w.low, c.low);
    w.close = c.close;
    w.volume = w.volume === null || c.volume === null ? null : w.volume + c.volume;
  }
  return out;
}
const monday = (ts: number) => ts - ((Math.floor(ts / DAY) + 3) % 7) * DAY - (ts % DAY);
export const weeks = (days: Candle[], at: number) => merge(days, (c, first) => monday(c.ts) !== monday(first.ts), monday, 5 * DAY, at);
/** A trading day has seven hourly bars: four make the first 4-hour bar, three the second. */
export const fourHours = (hours: Candle[], at: number) => merge(hours, (c, first, size) => size === 4 || Math.floor(c.ts / DAY) !== Math.floor(first.ts / DAY), (ts) => ts, 4 * 3600, at);

async function klines(symbol: string, interval: Interval, start: number): Promise<Candle[]> {
  const out: Candle[] = [];
  let cursor = start * 1000;
  while (cursor < Date.now() && out.length < 20_000) {
    const rows = (await get('binance', `/api/v3/klines?symbol=${encodeURIComponent(symbol)}USDT&interval=${interval}&startTime=${cursor}&limit=1000`)) as any[];
    out.push(...rows.map((r) => bar(Math.floor(r[0] / 1000), r[1], r[2], r[3], r[4], r[7], r[6] / 1000 < now())));
    if (rows.length < 1000) break;
    cursor = rows[rows.length - 1][6] + 1;
  }
  return out;
}
const GRAIN: Partial<Record<Interval, number>> = { '5m': 300, '15m': 900, '1h': 3600, '1d': 86400 };
async function coinbase(symbol: string, interval: Interval, start: number, price: number): Promise<Candle[]> {
  const step = GRAIN[interval];
  if (!step) throw new Fault(503, `Coinbase has no ${interval} bars`);
  const end = now();
  const jobs: Promise<any>[] = [];
  for (let a = Math.max(start, end - step * 300 * 12); a < end; a += step * 300) jobs.push(get('coinbase', `/products/${encodeURIComponent(symbol)}-USD/candles?granularity=${step}&start=${Math.floor(a)}&end=${Math.floor(Math.min(end, a + step * 299))}`));
  const list = tidy((await Promise.all(jobs)).flat().map((r: any[]) => bar(r[0], r[3], r[2], r[1], r[4], r[5] * r[4], r[0] + step <= now())));
  // Tickers are not unique: the newest bar must be current and agree with the price of this coin.
  const tail = list[list.length - 1];
  if (!tail || tail.ts < now() - Math.max(3 * step, 2 * DAY) || Math.abs(tail.close / price - 1) > 2 * MISMATCH) throw new Fault(503, 'Coinbase: the pair could not be confirmed as the same coin');
  return list;
}
async function pool(ref: string, interval: Interval): Promise<Candle[]> {
  const [unit, size] = ({ '5m': ['minute', 5], '15m': ['minute', 15], '1h': ['hour', 1], '4h': ['hour', 4], '1d': ['day', 1] } as Partial<Record<Interval, [string, number]>>)[interval] ?? ['', 0];
  if (!size) throw new Fault(503, `GeckoTerminal has no ${interval} bars`);
  const [network, address] = ref.split(/:(.*)/) as [string, string];
  const d = await get('geckoterminal', `/networks/${TO_GT[network] ?? network}/pools/${address}/ohlcv/${unit}?aggregate=${size}&limit=500&currency=usd`);
  return (d.data.attributes.ohlcv_list as number[][]).map((r) => bar(r[0]!, r[1], r[2], r[3], r[4], r[5], r[0]! + STEP[interval] <= now()));
}

async function live(id: string, interval: Interval, start: number): Promise<{ source: string; note: string; candles: Candle[] }> {
  const [kind, ref] = split(id);
  if (kind === 'dex') return { source: 'GeckoTerminal', note: '', candles: tidy(await pool(ref, interval)) };
  const { row } = await coinRow(ref);
  const reasons: string[] = [];
  const tick = (await ticks().catch(() => null))?.value.get(row.symbol);
  if (!STABLE.has(row.symbol)) {
    if (tick && Math.abs(tick.price / row.price - 1) < 2 * MISMATCH)
      try {
        return { source: 'Binance', note: 'USDT pair', candles: tidy(await klines(row.symbol, interval, start)) };
      } catch (e) {
        reasons.push((e as Error).message);
      }
    try {
      return { source: 'Coinbase', note: 'USD pair', candles: await coinbase(row.symbol, interval, start, row.price) };
    } catch (e) {
      reasons.push((e as Error).message);
    }
  }
  if (interval === '4h')
    try {
      const rows = (await get('coingecko', `/coins/${encodeURIComponent(ref)}/ohlc?vs_currency=usd&days=30`)) as number[][];
      // CoinGecko stamps the end of each bar; this app stamps the start.
      return { source: 'CoinGecko', note: 'No volume data', candles: tidy(rows.map((r) => bar(Math.floor(r[0]! / 1000) - 14400, r[1], r[2], r[3], r[4], null, r[0]! / 1000 <= now()))) };
    } catch (e) {
      reasons.push((e as Error).message);
    }
  throw unavailable(`Price history for ${row.symbol}`, reasons);
}
const open = (b: Bars): Candle[] => b.bars.map((r, i) => ({ ts: r[0], open: r[1], high: r[2], low: r[3], close: r[4], volume: r[5], closed: !(b.open && i === b.bars.length - 1) }));

async function stored(id: string, interval: Interval, brief = false): Promise<History | null> {
  const direct = (brief && (await recent(id))) || (interval === '1d' || interval === '1h' || interval === '4h' ? await history(id, interval) : undefined);
  const base = direct ?? (interval === '1w' ? await history(id, '1d') : interval === '4h' ? await history(id, '1h') : undefined);
  if (!base) return null;
  let candles = open(base);
  if (!direct) candles = interval === '1w' ? weeks(candles, base.fetched_at) : fourHours(candles, base.fetched_at);
  return { candles, provenance: prov(base.source, base.fetched_at, { status: 'saved', delay_minutes: base.delay, note: base.note }) };
}
/** Bars from one single source. The last one may still be forming (`closed` is false). */
export async function candles(id: string, interval: Interval, start: number, brief = false): Promise<History> {
  const [kind] = split(id);
  const reasons: string[] = [];
  if (net.live && (kind === 'crypto' || kind === 'dex')) {
    // A longer history that is already here also answers a question about a shorter one.
    const key = `bars:${id}:${interval}`;
    const known = peek<{ start: number }>(key);
    const reach = known ? Math.min(start, known.value.start) : start;
    try {
      const k = await cached(known && start < known.value.start ? `${key}:${start}` : key, Math.min(Math.max(STEP[interval] / 5, 60), 1800), async () => ({ start: reach, ...(await live(id, interval, reach)) }));
      const list = k.value.candles.filter((c) => c.ts >= start - STEP[interval]);
      if (list.length) return { candles: list, provenance: { ...from(k.value.source, k), note: k.value.note } };
    } catch (e) {
      reasons.push(...((e as Fault).reasons?.length ? (e as Fault).reasons : [(e as Error).message]));
    }
  }
  const s = await stored(id, interval, brief);
  const list = s?.candles.filter((c) => c.ts >= start - STEP[interval]);
  if (s && list?.length) return { ...s, candles: list };
  const ref = await asset(id);
  const kept = (await tables()).history[id] ?? [];
  throw unavailable(`${interval === '1d' ? 'Daily price' : 'Price'} history for ${ref.symbol}`, [...reasons, kept.length ? `The saved data has ${kept.includes('1h') ? 'hourly, 4-hour,' : ''} daily and weekly bars of this asset` : 'The saved data has no history of this asset']);
}
/** Whether the newest known price of a stock is still the current one. */
export const settled = (p: Provenance): boolean => (marketStatus().open ? now() - p.fetched_at < 45 * 60 : p.fetched_at >= lastSettled());

/** Large liquid coins and known meme coins of the current table, then funds and companies. */
export async function scanList(): Promise<string[]> {
  const { rows } = await crypto();
  const coins = rows.filter((r) => !pegged(r) && (r.volume_24h ?? 0) > 5e6).slice(0, 60).map((r) => r.id);
  coins.push(...rules.memes.filter((c) => !coins.includes(c) && rows.some((r) => r.id === c)));
  return [...coins.map((c) => `crypto:${c}`), ...rules.scan_stocks];
}
