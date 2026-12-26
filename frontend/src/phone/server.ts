/** Answers the same questions as the server of the PC version, but inside the page. The screens do not know the difference. */
import type { Interval, Settings, SystemStatus, UiSettings, Watchlist } from '@/api/types';
import * as alerts from './alerts';
import * as analyst from './analyst';
import { CATALOGUE } from './backtest';
import { marketStatus } from './hours';
import * as lab from './lab';
import { OrderError } from './ledger';
import * as market from './market';
import * as memes from './memes';
import { connect, Fault, forget, get as call, net, now, SOURCES, sources, unavailable, wake, type SourceName } from './net';
import * as news from './news';
import * as paper from './paper';
import * as q from './quant';
import * as scanner from './scanner';
import { renew, tables } from './saved';
import { copy, join } from './copy';
import { backup, erase, keeps, read, restore, write } from './store';
import * as tests from './tests';

const DAY = 86400;
export const VERSION = '1.1.0';

/** Tells the screens what changed, like the event stream of the PC version. */
export const emit = (topic: string, data: Record<string, unknown> = {}) => void window.dispatchEvent(new CustomEvent('apex:event', { detail: { topic, ts: now(), data } }));

/* ---- small pieces ---- */
const UI: UiSettings = { tone: 'charcoal', direction: 'green-red', density: 'compact', motion: true, analyst_open: true, nav_open: true, activity_open: false };
const settings = (): Settings => ({ ui: UI, intervals: {}, layouts: {}, ...read<Partial<Settings>>('settings', {}) });

type List = Watchlist & { items: { asset_id: string; symbol: string; name: string }[] };
const START: List[] = [{ id: 1, name: 'Favorites', is_favorites: 1, items: [] }];
const lists = () => read<List[]>('watchlists', START);
function changeList(id: number, change: (l: List) => List | null): List[] {
  if (!lists().some((l) => l.id === id)) throw new Fault(404, 'Watchlist not found');
  return write('watchlists', lists().flatMap((l) => (l.id === id ? (change(l) ?? []) : l)));
}
const listName = (body: any): string => {
  const name = String(body?.name ?? '').trim().slice(0, 60);
  if (!name) throw new RangeError('Give the list a name');
  return name;
};
function found<T>(value: T, what: string): NonNullable<T> {
  if (!value) throw new Fault(404, `${what} not found`);
  return value;
}

async function status(): Promise<SystemStatus> {
  const t = await tables();
  const providers = net.blocked ? [] : sources();
  return {
    version: `${VERSION} for iPhone`, mode: 'live', synthetic: false, market: marketStatus(), providers, jobs: [], local: true, unread_alerts: alerts.unread(), online: net.live || net.blocked || !net.tried,
    ai: { enabled: false, available: false, model: null, models: [], memory_gb: 0, recommended: { model: '', download_gb: 0 }, error: analyst.NO_MODEL }, phone: { saved_at: t.made_at, live: net.live, blocked: net.blocked, keeps, copy: copy.state },
  };
}

/* ---- market questions ---- */
async function movers(kind: string, limit: number) {
  const table = kind === 'stock' ? await market.stocks('stocks') : await market.crypto();
  const pool = (table.rows as any[])
    .filter((r) => (kind === 'stock' ? r.change_pct !== null : (r.volume_24h ?? 0) >= 1e6 && r.change_24h !== null && !market.pegged(r)))
    .map((r) => ({ asset_id: r.asset_id, symbol: r.symbol, name: r.name, image: r.image ?? null, price: r.price, change: kind === 'stock' ? r.change_pct : r.change_24h, volume_24h: r.volume_24h ?? null, volume: r.volume ?? null, sparkline: r.sparkline }))
    .sort((a, b) => a.change - b.change);
  return {
    gainers: pool.filter((r) => r.change > 0).reverse().slice(0, limit), losers: pool.filter((r) => r.change < 0).slice(0, limit), up: pool.filter((r) => r.change > 0).length, down: pool.filter((r) => r.change < 0).length,
    rule: kind === 'stock' ? `the ${table.rows.length} large companies in the stock table` : 'coins with at least $1M traded in 24 h', provenance: table.provenance,
  };
}
async function volatility() {
  const start = (await market.clock()) - 420 * DAY;
  return {
    rows: await Promise.all(['crypto:bitcoin', 'crypto:ethereum', 'crypto:solana', 'etf:SPY', 'etf:QQQ'].map(async (id) => {
      const asset = await market.asset(id);
      try {
        const h = await market.candles(id, '1d', start);
        const c = h.candles.filter((b) => b.closed).map((b) => b.close);
        if (c.length < 40) return { asset, error: 'Not enough history' };
        const logs = c.slice(1).map((v, i) => Math.log(v / c[i]!));
        const series = q.rollingStd(logs, 30).slice(29).map((v) => v * Math.sqrt((30 / 29) * q.perYear(asset.kind, '1d')) * 100);
        const value = q.last(series);
        return { asset, value, low: Math.min(...series), high: Math.max(...series), percentile: (series.filter((v) => v <= value).length / series.length) * 100, provenance: h.provenance };
      } catch (e) {
        return { asset, error: (e as Error).message };
      }
    })),
  };
}
async function assetInfo(id: string) {
  const [asset, quote] = [await market.asset(id), await market.quote(id)];
  const table = asset.kind === 'crypto' ? await market.crypto() : asset.kind === 'stock' ? await market.stocks('stocks') : null;
  return { asset, quote, row: (table?.rows as { asset_id: string }[] | undefined)?.find((r) => r.asset_id === id) ?? null, market: asset.kind === 'crypto' || asset.kind === 'dex' ? null : marketStatus() };
}
const SPAN: Record<Interval, number> = { '5m': 5, '15m': 12, '1h': 45, '4h': 150, '1d': 3 * 365, '1w': 8 * 365 };
const LOOK: Record<Interval, number> = { '5m': 5, '15m': 15, '1h': 60, '4h': 200, '1d': 420, '1w': 3000 };
function interval(text: string | null): Interval {
  const i = (text ?? '1d') as Interval;
  if (!SPAN[i]) throw new RangeError('Unknown interval');
  return i;
}
async function chart(id: string, i: Interval, days: number | null) {
  const { candles, provenance } = await market.candles(id, i, (await market.clock()) - (days ?? SPAN[i]) * DAY);
  const [h, l, c] = [candles.map((b) => b.high), candles.map((b) => b.low), candles.map((b) => b.close)];
  const [macd, macd_signal, macd_hist] = q.macd(c);
  const [bb_lower, bb_middle, bb_upper] = q.bollinger(c);
  const series: Record<string, q.Arr> = { sma20: q.sma(c, 20), sma50: q.sma(c, 50), sma200: q.sma(c, 200), ema20: q.ema(c, 20), ema50: q.ema(c, 50), bb_lower, bb_middle, bb_upper, rsi: q.rsi(c), macd, macd_signal, macd_hist, atr: q.atr(h, l, c) };
  const short = market.STEP[i] < 14400; // within the day VWAP restarts every session, on longer bars it is a rolling average
  if (candles.some((b) => b.volume !== null)) {
    const v = candles.map((b) => b.volume ?? 0);
    series.volume_sma = q.sma(v, 20);
    series.vwap = q.vwap(h, l, c, v, short ? { session: candles.map((b) => Math.floor(b.ts / DAY)) } : { n: 20 });
  }
  return { interval: i, candles, indicators: Object.fromEntries(Object.entries(series).map(([k, x]) => [k, x.map(q.orNull)])), vwap_kind: short ? 'session' : 'rolling 20 bars', provenance };
}
async function analysis(id: string, i: Interval) {
  const asset = await market.asset(id);
  const { candles, provenance } = await market.candles(id, i, (await market.clock()) - LOOK[i] * DAY);
  return { asset, snapshot: q.flat(q.snapshot(candles, asset.kind, i)), scan: asset.kind === 'index' ? null : await scanner.explain(id).catch(() => null), provenance };
}
async function correlation(ids: string[], days: number) {
  if (!(days >= 30 && days <= 365)) throw new RangeError('Use between 30 and 365 days');
  const start = (await market.clock()) - (days + 5) * DAY;
  const missing: string[] = [];
  const have: { asset: Awaited<ReturnType<typeof market.asset>>; close: Map<number, number> }[] = [];
  let error: unknown;
  for (const id of [...new Set(ids)].slice(0, 8)) {
    const asset = await market.asset(id);
    try {
      have.push({ asset, close: new Map((await market.candles(id, '1d', start)).candles.filter((b) => b.closed).map((b) => [b.ts, b.close])) });
    } catch (e) {
      missing.push(asset.symbol);
      error = e;
    }
  }
  if (error && have.length < 2) throw error;
  const matrix = have.map((a) =>
    have.map((b) => {
      if (a === b) return 1;
      const shared = [...a.close.keys()].filter((t) => b.close.has(t)).sort((x, y) => x - y).slice(-days);
      return q.correlation(shared.map((t) => a.close.get(t)!), shared.map((t) => b.close.get(t)!));
    }),
  );
  return { assets: have.map((h) => h.asset), matrix, days, missing, note: 'Pearson correlation of daily returns on shared trading days' };
}
async function quotes(ids: string[]) {
  return Object.fromEntries(await Promise.all([...new Set(ids)].slice(0, 60).map(async (id) => [id, await market.quote(id).catch((e: Error) => ({ error: e.message }))])));
}
async function testSource(name: string) {
  if (!(name in SOURCES)) throw new Fault(404, 'Unknown source');
  const path: Record<SourceName, string> = {
    binance: '/api/v3/ping', coingecko: '/ping', coinpaprika: '/global', coinbase: '/products/BTC-USD/ticker', dexscreener: '/latest/dex/search?q=PEPE', geckoterminal: '/networks/trending_pools?page=1', feargreed: '/fng/?limit=1', wsj: '/RSSMarketsMain',
    gdelt: '/api/v2/doc/doc?query=bitcoin&mode=ArtList&format=json&maxrecords=5',
  };
  wake(name as SourceName);
  try {
    await call(name as SourceName, path[name as SourceName], name === 'wsj' ? 'text' : 'json');
    return { ok: true, message: `${SOURCES[name as SourceName].label} answered` };
  } catch (e) {
    return { ok: false, message: (e as Error).message };
  }
}

/* ---- the list of endpoints ---- */
interface Ask {
  args: string[];
  query: URLSearchParams;
  body: any;
}
type Handler = (a: Ask) => unknown;
const routes: [string, RegExp, Handler][] = [];
const on = (method: string, path: string, handler: Handler) => void routes.push([method, new RegExp(`^${path.replace(/:\w+/g, '([^/]+)')}$`), handler]);
const get = (path: string, handler: Handler) => on('GET', path, handler);
const id = (a: Ask, i = 0) => Number(a.args[i]);

get('access/me', () => ({ local: true, paired: false, device: null }));
get('access/devices', () => []);
get('status', status);
get('settings', settings);
on('PUT', 'settings/ui', ({ body }) => (write('settings', { ...settings(), ui: { ...UI, ...body } }), settings().ui));
on('PUT', 'settings/layout/:device', ({ args, body }) => write('settings', { ...settings(), layouts: { ...settings().layouts, [args[0]!]: body.widgets } }).layouts);
on('POST', 'providers/:name/test', ({ args }) => testSource(args[0]!));

get('crypto', market.crypto);
get('crypto/global', market.totals);
get('crypto/trending', market.trending);
get('crypto/sentiment', market.sentiment);
get('crypto/:id/detail', ({ args }) => market.detail(market.split(`crypto:${args[0]}`)[1]));
get('stocks', () => market.stocks('stocks'));
get('stocks/etfs', () => market.stocks('etfs'));
get('stocks/indices', () => market.stocks('indices'));
get('movers', ({ query }) => movers(query.get('kind') ?? 'crypto', Math.min(25, Number(query.get('limit') ?? 6))));
get('volatility', volatility);
get('search', ({ query }) => market.search((query.get('q') ?? '').slice(0, 60)));
get('assets/:id', ({ args }) => assetInfo(args[0]!));
get('assets/:id/candles', ({ args, query }) => chart(args[0]!, interval(query.get('interval')), query.get('days') ? Number(query.get('days')) : null));
get('assets/:id/analysis', ({ args, query }) => analysis(args[0]!, interval(query.get('interval'))));
get('correlation', ({ query }) => correlation((query.get('assets') ?? '').split(',').filter(Boolean), Number(query.get('days') ?? 90)));
get('quotes', ({ query }) => quotes((query.get('ids') ?? '').split(',').filter(Boolean)));

get('scanner', () => ({ latest: scanner.latest(), progress: scanner.progress }));
on('POST', 'scanner/run', () => {
  void scanner.run(() => emit('scanner'));
  return { ...scanner.progress };
});
get('scanner/config', scanner.config);
on('PUT', 'scanner/config', ({ body }) => scanner.saveConfig(body.factors));
get('memes', memes.discover);
get('memes/search', ({ query }) => memes.find((query.get('q') ?? '').slice(0, 60)));
get('memes/:id', ({ args }) => memes.token(args[0]!));

get('news', ({ query }) => news.list({ category: query.get('category') ?? '', asset: query.get('asset') ?? '', topic: query.get('topic') ?? '', q: query.get('q') ?? '', relevance: query.get('relevance') ?? '', limit: Number(query.get('limit') ?? 60) }));
get('news/web', ({ query }) => news.web(query.get('q') ?? ''));
on('POST', 'news/refresh', async () => {
  if (!(await connect())) throw unavailable('New stories', ['this page shows the news that was saved with it']);
  forget('feed:');
  await news.list({});
  emit('news');
  return {};
});
get('news/feeds', news.feeds);
on('PUT', 'news/feeds', ({ body }) => (write('feeds-off', body.off), emit('news'), news.feeds()));

get('paper', paper.portfolio);
get('paper/performance', paper.performance);
get('paper/history', paper.past);
on('POST', 'paper/preview', ({ body }) => paper.preview(body));
on('POST', 'paper/orders', async ({ body }) => {
  const order = await paper.place(body);
  emit('paper');
  return order;
});
on('DELETE', 'paper/orders/:id', async (a) => ({ cancelled: found(await paper.cancel(id(a)), 'Open order') }));
on('POST', 'paper/reset', ({ body }) => (paper.reset(body?.starting_cash ?? undefined), paper.portfolio()));
get('paper/config', paper.config);
on('PUT', 'paper/config', ({ body }) => paper.saveConfig(body));

get('backtests/catalogue', () => CATALOGUE);
get('backtests', tests.list);
on('POST', 'backtests', ({ body }) => tests.backtest(body));
get('backtests/:id', (a) => found(tests.one(id(a)), 'Backtest'));
on('DELETE', 'backtests/:id', (a) => ({ deleted: found(tests.remove(id(a)), 'Backtest') }));

get('lab', lab.overview);
get('lab/predictions', ({ query }) => lab.predictions(Number(query.get('limit') ?? 100), query.get('before') ? Number(query.get('before')) : undefined));
on('POST', 'lab/forecast', ({ body }) => lab.forecast(body.asset_id, body.horizon ?? '7d'));
on('POST', 'lab/resolve', async () => ({ resolved: await lab.resolve() }));
on('PUT', 'lab/auto', async ({ body }) => {
  for (const a of body.assets) await market.asset(a);
  return lab.saveAuto(body);
});

get('watchlists', lists);
on('POST', 'watchlists', ({ body }) => write('watchlists', [...lists(), { id: Math.max(...lists().map((l) => l.id)) + 1, name: listName(body), is_favorites: 0, items: [] }]));
on('PATCH', 'watchlists/:id', (a) => changeList(id(a), (l) => ({ ...l, name: listName(a.body) })));
on('DELETE', 'watchlists/:id', (a) => changeList(id(a), (l) => (l.is_favorites ? l : null)));
on('PUT', 'watchlists/:id/order', (a) => changeList(id(a), (l) => ({ ...l, items: [...l.items].sort((x, y) => a.body.asset_ids.indexOf(x.asset_id) - a.body.asset_ids.indexOf(y.asset_id)) })));
on('PUT', 'watchlists/:id/items/:asset', async (a) => {
  const ref = await market.asset(a.args[1]!);
  return changeList(id(a), (l) => (l.items.some((i) => i.asset_id === ref.id) ? l : { ...l, items: [...l.items, { asset_id: ref.id, symbol: ref.symbol, name: ref.name }] }));
});
on('DELETE', 'watchlists/:id/items/:asset', (a) => changeList(id(a), (l) => ({ ...l, items: l.items.filter((i) => i.asset_id !== a.args[1]) })));

get('alerts', alerts.list);
on('POST', 'alerts', ({ body }) => alerts.create(body));
on('POST', 'alerts/read', () => (alerts.markRead(), emit('alerts', { kind: 'read' }), { ok: true }));
on('PATCH', 'alerts/:id', (a) => ({ enabled: a.body.enabled, ok: found(alerts.enable(id(a), !!a.body.enabled), 'Alert') }));
on('DELETE', 'alerts/:id', (a) => ({ deleted: found(alerts.remove(id(a)), 'Alert') }));

get('analyst/status', async () => (await status()).ai);
get('analyst/conversations', analyst.conversations);
get('analyst/conversations/:id', (a) => found(analyst.conversation(id(a)), 'Conversation'));
on('DELETE', 'analyst/conversations/:id', (a) => (analyst.removeConversation(id(a)), { deleted: true }));
on('POST', 'analyst/ask', async ({ body }) => {
  if (!String(body.question ?? '').trim()) throw new RangeError('Ask a question');
  if (body.asset_id) await market.asset(body.asset_id);
  return new Response((await analyst.ask(String(body.question).slice(0, 2000), body.conversation_id, body.asset_id)).map((e) => `${JSON.stringify(e)}\n`).join(''));
});

get('phone/backup', () => ({ text: backup() }));
on('POST', 'phone/restore', ({ body }) => (restore(String(body.text ?? '')), paper.reload(), { ok: true }));
on('POST', 'phone/erase', () => (erase(), paper.reload(), { ok: true }));

const answer = (body: unknown, code = 200) => new Response(JSON.stringify(body), { status: code, headers: { 'content-type': 'application/json' } });

let joined: Promise<void> | null = null;
/** Same signature and same kind of answer as a request to the server of the PC version. */
export async function handle(path: string, init?: { method?: string; body?: string; signal?: AbortSignal | null }): Promise<Response> {
  await (joined ??= join(() => (paper.reload(), emit('all'))));
  void start();
  const [name = '', search = ''] = path.split(/\?(.*)/);
  const method = init?.method ?? 'GET';
  for (const [m, pattern, handler] of routes) {
    const hit = m === method ? pattern.exec(name) : null;
    if (!hit) continue;
    try {
      if (!net.tried && !net.blocked) await connect();
      const result = await handler({ args: hit.slice(1).map(decodeURIComponent), query: new URLSearchParams(search), body: init?.body ? JSON.parse(init.body) : {} });
      return result instanceof Response ? result : answer(result ?? null);
    } catch (e) {
      if (e instanceof Fault) return answer({ error: e.message, reasons: e.reasons }, e.status);
      if (e instanceof OrderError || e instanceof RangeError) return answer({ error: e.message }, 400);
      console.error(name, e);
      return answer({ error: 'Something went wrong in the app' }, 500);
    }
  }
  return answer({ error: `This is not part of the phone edition (${name})` }, 404);
}

/* ---- what the PC version does in the background happens here while the app is open ---- */
let started: Promise<void> | null = null;
let ticks = 0;
async function tick(): Promise<void> {
  if (document.visibilityState === 'hidden') return;
  ticks += 1;
  const was = net.live;
  if (!net.live && ticks % 2 === 0) await connect();
  if (net.live !== was) emit('market');
  if (net.live) emit('market');
  if (!net.blocked && ticks % 20 === 0 && (await renew())) for (const topic of ['market', 'news', 'scanner']) emit(topic);
  for (const o of await paper.match()) emit('paper', o);
  if (net.live && now() - paper.lastRecord() > 900) await paper.record();
  if (ticks % 2 === 0) for (const a of await alerts.check()) emit('alerts', { kind: 'fired', ...a });
  if (ticks % 10 === 1 && (await lab.resolve()) + (await lab.runAuto())) emit('lab');
  if (net.live && ticks % 20 === 0) emit('news');
}
function start(): Promise<void> {
  started ??= (async () => {
    await connect();
    const last = scanner.latest();
    const at = await market.clock();
    // The first scan runs by itself, and again when the data is newer than the last result.
    if (!last || last.finished_at < at - 1800) setTimeout(() => void scanner.run(() => emit('scanner')).catch(console.error), 1500);
    const beat = () => void tick().catch(console.error);
    setInterval(beat, 30_000);
    setTimeout(beat, 4000);
    document.addEventListener('visibilitychange', () => document.visibilityState === 'visible' && beat());
  })();
  return started;
}
