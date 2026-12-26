/** The data that comes with the app, written by scripts/phone_data.py. It is always marked with its age and never shown as live. */
import type { Coin, GlobalStats, Meme, News, Pair, Provenance, Rows, Sentiment, Stock, TrendingCoin, Value } from '@/api/types';
import { Fault, now } from './net';

export interface Tables {
  made_at: number;
  history: Record<string, string[]>;
  crypto: Rows<Coin & { price_source?: string; price_as_of?: number }>;
  stocks: Rows<Stock & { as_of: number | null; previous_close: number | null }>;
  etfs: Rows<Stock & { as_of: number | null }>;
  indices: Rows<Stock & { as_of: number | null }>;
  global: Value<GlobalStats>;
  trending: Value<TrendingCoin[]>;
  sentiment: Value<Sentiment>;
}
export interface Bars {
  source: string;
  fetched_at: number;
  delay: number;
  note: string;
  open: boolean;
  bars: [number, number, number, number, number, number | null][];
}
export interface SavedMemes {
  sources: { name: string; error: string | null; provenance: Provenance | null }[];
  tokens: { pair: Pair & { boosts?: number }; promoted: string | boolean | null; found_by: string[]; provenance: Provenance; holders?: Meme['holders'] }[];
}
const files = new Map<string, Promise<unknown>>();
function file<T>(name: string): Promise<T> {
  let job = files.get(name) as Promise<T> | undefined;
  if (!job) {
    job = fetch(`data/${name}`, { cache: 'no-cache' }).then(
      (r) => {
        if (!r.ok) throw new Fault(503, 'The saved data could not be read');
        return r.json() as Promise<T>;
      },
      () => {
        throw new Fault(503, 'The saved data could not be loaded. Check the connection.');
      },
    );
    job.catch(() => files.delete(name));
    files.set(name, job);
  }
  return job;
}
export const tables = () => file<Tables>('tables.json');
export const savedNews = () => file<News>('news.json');
export const savedMemes = () => file<SavedMemes>('memes.json');

export const SHARDS = 24;
export function shard(id: string): string {
  let h = 0;
  for (const c of id) h = (Math.imul(h, 31) + c.charCodeAt(0)) >>> 0;
  return String(h % SHARDS).padStart(2, '0');
}
/** Daily bars are in the d files, shorter ones in the h files. Several assets share a file. */
export async function history(id: string, interval: '1d' | '4h' | '1h'): Promise<Bars | undefined> {
  const has = (await tables()).history[id];
  if (!has?.includes(interval)) return undefined;
  return (await file<Record<string, Record<string, Bars>>>(`${interval === '1d' ? 'd' : 'h'}${shard(id)}.json`))[id]?.[interval];
}
/** The last 200 days of what the scanner looks at, in one small file. */
export const recent = (id: string): Promise<Bars | undefined> => file<Record<string, Bars>>('scan.json').then((f) => f[id], () => undefined);
/** Marks a value as saved. Its time stays the real one, so its age is always visible. */
export const saved = (p: Provenance): Provenance => ({ ...p, status: 'saved', note: p.note || 'Saved with the app' });

/** Reads the tables again, because a host may renew them. Returns true when they are newer. */
export async function renew(): Promise<boolean> {
  const before = await tables();
  files.delete('tables.json');
  try {
    const after = await tables();
    if (after.made_at <= before.made_at) return false;
    for (const name of [...files.keys()]) if (name !== 'tables.json') files.delete(name);
    return true;
  } catch {
    files.set('tables.json', Promise.resolve(before));
    return false;
  }
}
export const age = async () => now() - (await tables()).made_at;
