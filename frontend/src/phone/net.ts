/**
 * Requests to public sources, straight from the phone. Only sources that allow this (CORS) are listed.
 * Where the page may not contact them, or without internet, the app uses the data that was saved with it.
 */
import type { ProviderHealth } from '@/api/types';

export class Fault extends Error {
  constructor(
    public status: number,
    message: string,
    public reasons: string[] = [],
  ) {
    super(message);
  }
}
/** No source could answer. Never answered with an invented value. */
export const unavailable = (what: string, reasons: string[] = []) => new Fault(503, `${what}: not available right now`, reasons);

interface Source {
  label: string;
  url: string;
  used_for: string;
  per_minute: number;
}
export const SOURCES = {
  binance: { label: 'Binance', url: 'https://data-api.binance.vision', used_for: 'Crypto prices and history', per_minute: 240 },
  coingecko: { label: 'CoinGecko', url: 'https://api.coingecko.com/api/v3', used_for: 'Crypto market table and coin details', per_minute: 5 },
  coinpaprika: { label: 'CoinPaprika', url: 'https://api.coinpaprika.com/v1', used_for: 'Crypto totals and reserve table', per_minute: 10 },
  coinbase: { label: 'Coinbase', url: 'https://api.exchange.coinbase.com', used_for: 'Reserve price history', per_minute: 120 },
  dexscreener: { label: 'DexScreener', url: 'https://api.dexscreener.com', used_for: 'New and promoted tokens', per_minute: 50 },
  geckoterminal: { label: 'GeckoTerminal', url: 'https://api.geckoterminal.com/api/v2', used_for: 'Token pools and their history', per_minute: 10 },
  feargreed: { label: 'alternative.me', url: 'https://api.alternative.me', used_for: 'Fear & greed index', per_minute: 2 },
  wsj: { label: 'WSJ and MarketWatch', url: 'https://feeds.content.dowjones.io/public/rss', used_for: 'Market news', per_minute: 10 },
  gdelt: { label: 'GDELT', url: 'https://api.gdeltproject.org', used_for: 'News search', per_minute: 6 },
} satisfies Record<string, Source>;
export type SourceName = keyof typeof SOURCES;

interface Health {
  calls: number[];
  today: number;
  day: string;
  last_success: number | null;
  last_error: string | null;
  last_error_at: number | null;
  latency: number | null;
  pause: number;
  failures: number;
}
const health = Object.fromEntries(Object.keys(SOURCES).map((k) => [k, { calls: [], today: 0, day: '', last_success: null, last_error: null, last_error_at: null, latency: null, pause: 0, failures: 0 }])) as unknown as Record<SourceName, Health>;
export const now = () => Date.now() / 1000;
const sleep = (s: number) => new Promise((done) => setTimeout(done, s * 1000));

/** `blocked`: the place where the page is shown forbids outside connections. That does not change while it is open. */
export const net = { live: false, blocked: false, tried: false };
if (typeof document !== 'undefined')
  document.addEventListener('securitypolicyviolation', (e) => {
    if (e.effectiveDirective === 'connect-src') net.blocked = true;
  });

let trying: Promise<boolean> | null = null;
/** Finds out once whether live data is possible, and again later after a failure. */
export function connect(): Promise<boolean> {
  if (net.live || net.blocked) return Promise.resolve(net.live);
  trying ??= (async () => {
    for (const [name, path] of [['binance', '/api/v3/ping'], ['coingecko', '/ping']] as const) {
      try {
        const r = await fetch(SOURCES[name].url + path, { signal: AbortSignal.timeout(8000) });
        if (r.ok) net.live = true;
      } catch {
        await sleep(0.05); // the browser reports a forbidden connection just after the failure
      }
      if (net.live || net.blocked) break;
    }
    net.tried = true;
    trying = null;
    return net.live;
  })();
  return trying;
}

export async function get(name: SourceName, path: string, as: 'json' | 'text' = 'json'): Promise<any> {
  const h = health[name];
  const spec = SOURCES[name];
  if (net.blocked) throw new Fault(503, `${spec.label}: outside connections are not allowed here`);
  if (h.pause > now()) throw new Fault(503, `${spec.label}: paused for ${Math.ceil(h.pause - now())} s`);
  h.calls = h.calls.filter((t) => t > now() - 60);
  if (h.calls.length >= spec.per_minute) {
    const wait = h.calls[h.calls.length - spec.per_minute]! + 60 - now();
    if (wait > 15) throw new Fault(503, `${spec.label}: its limit of ${spec.per_minute} calls a minute is reached`);
    h.calls.push(now() + wait);
    await sleep(wait);
  } else h.calls.push(now());
  const day = new Date().toDateString();
  if (h.day !== day) Object.assign(h, { day, today: 0 });
  h.today += 1;
  const started = performance.now();
  try {
    const r = await fetch(spec.url + path, { signal: AbortSignal.timeout(name === 'gdelt' ? 40_000 : 15_000) });
    if (r.status === 429 || r.status === 418) {
      h.pause = now() + Math.min(900, 15 * 2 ** h.failures);
      throw new Error('asked for a pause');
    }
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const value: unknown = as === 'json' ? await r.json() : await r.text();
    Object.assign(h, { last_success: now(), last_error: null, failures: 0, latency: Math.round(performance.now() - started) });
    net.live = true;
    return value;
  } catch (e) {
    const why = e instanceof DOMException && e.name === 'TimeoutError' ? 'no answer in time' : e instanceof SyntaxError ? 'unexpected answer' : e instanceof TypeError ? 'no connection' : (e as Error).message;
    // "Not found" is an answer about one asset, not a fault of the source.
    if (why === 'HTTP 404' || why === 'HTTP 400') throw new Fault(404, `${spec.label}: ${why}`);
    h.failures += 1;
    Object.assign(h, { last_error: why, last_error_at: now() });
    if (why === 'no connection') net.live = Object.values(health).some((x) => (x.last_success ?? 0) > now() - 60);
    throw new Fault(503, `${spec.label}: ${why}`);
  }
}
/** Undoes the count of a pause, for the Test button in Settings. */
export const wake = (name: SourceName) => void (health[name].pause = 0);

export const sources = (): ProviderHealth[] =>
  (Object.keys(SOURCES) as SourceName[]).map((name) => {
    const h = health[name];
    const s = SOURCES[name];
    return {
      name, label: s.label, used_for: s.used_for, needs_key: false, has_key: false, state: net.blocked ? 'blocked' : h.last_error ? 'degraded' : h.last_success ? 'ok' : 'unused', last_success: h.last_success,
      last_error: h.last_error, last_error_at: h.last_error_at, latency_ms: h.latency, calls_today: h.today, per_minute: s.per_minute, per_day: null, retry_in_s: h.pause > now() ? h.pause - now() : null,
    };
  });

/** One value per key: fresh from the source, or the last one while it is young enough. Two callers share one request. */
interface Kept<T> {
  at: number;
  value: T;
}
const kept = new Map<string, Kept<unknown>>();
const running = new Map<string, Promise<unknown>>();
export async function cached<T>(key: string, ttl: number, load: () => Promise<T>): Promise<Kept<T> & { stale: boolean }> {
  const old = kept.get(key) as Kept<T> | undefined;
  if (old && now() - old.at < ttl) return { ...old, stale: false };
  let job = running.get(key) as Promise<Kept<T>> | undefined;
  if (!job) {
    job = load()
      .then((value) => {
        const k = { at: now(), value };
        kept.set(key, k);
        return k;
      })
      .finally(() => running.delete(key));
    running.set(key, job);
  }
  try {
    return { ...(await job), stale: false };
  } catch (e) {
    if (old) return { ...old, stale: true };
    throw e;
  }
}
export const peek = <T,>(key: string): Kept<T> | undefined => kept.get(key) as Kept<T> | undefined;
export const forget = (start: string) => [...kept.keys()].filter((k) => k.startsWith(start)).forEach((k) => kept.delete(k));
