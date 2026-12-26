/** Alerts are checked while the app is open. They fire when a condition becomes true, not while it stays true. */
import type { Alert, AlertEvent, AlertKind, Alerts } from '@/api/types';
import { asset, candles, clock, quote, split } from './market';
import { Fault, net, now, unavailable } from './net';
import * as news from './news';
import { flat, snapshot } from './quant';
import { latest } from './scanner';
import { read, write } from './store';
import { fixed, general, signed } from './text';

const LABELS: Record<AlertKind, string> = { price_above: 'Price above', price_below: 'Price below', change_24h: '24 h move', volume_ratio: 'Unusual volume', volatility: 'Volatility', news: 'News', scanner_score: 'Scanner score' };
type Row = Omit<Alert, 'label'> & { last_state: number | null; cursor: number };
const rows = () => read<Row[]>('alerts', []);
const save = (list: Row[]) => write('alerts', list);
const events = () => read<AlertEvent[]>('events', []);
export const unread = () => events().filter((e) => !e.read).length;

export interface Request {
  kind: AlertKind;
  asset_id?: string | null;
  threshold?: number | null;
  keyword?: string | null;
  repeat?: boolean;
  cooldown_s?: number;
}
export async function create(r: Request): Promise<Alert> {
  const keyword = (r.keyword ?? '').trim().slice(0, 80) || null;
  if (!LABELS[r.kind]) throw new RangeError('Unknown kind of alert');
  if (r.asset_id) split(r.asset_id);
  if (r.kind === 'news') {
    if (!r.asset_id && !keyword) throw new RangeError('Choose an asset or enter a word to watch for');
  } else if (!r.threshold || !(r.threshold > 0)) throw new RangeError('Enter a value');
  else if (r.kind !== 'scanner_score' && !r.asset_id) throw new RangeError('Choose an asset');
  const list = rows();
  const row: Row = {
    id: Math.max(0, ...list.map((a) => a.id)) + 1, created_at: now(), kind: r.kind, asset_id: r.asset_id ?? null, symbol: r.asset_id ? (await asset(r.asset_id)).symbol : null, threshold: r.threshold ?? null, keyword, repeat: Number(!!r.repeat),
    cooldown_s: Math.min(7 * 86400, Math.max(60, r.cooldown_s ?? 3600)), enabled: 1, last_fired_at: null, last_state: null, cursor: now(),
  };
  if (r.kind !== 'news' && r.kind !== 'scanner_score') row.last_state = await measure(row).then(([hit]) => Number(hit), () => null);
  save([...rows(), row]);
  return { ...row, label: LABELS[row.kind], already_true: !!row.last_state };
}
export const list = (): Alerts => ({ alerts: rows().map((a) => ({ ...a, label: LABELS[a.kind] })).sort((a, b) => b.enabled - a.enabled || b.id - a.id), events: events().slice(0, 100), unread: unread() });
export function enable(id: number, on: boolean): boolean {
  const all = rows();
  const a = all.find((x) => x.id === id);
  if (a) save(all.map((x) => (x === a ? { ...a, enabled: Number(on), last_state: null, cursor: now() } : x)));
  return !!a;
}
export function remove(id: number): boolean {
  const all = rows();
  save(all.filter((a) => a.id !== id));
  return all.some((a) => a.id === id);
}
export const markRead = () => void write('events', events().map((e) => ({ ...e, read: 1 })));

/** (condition holds, sentence). Fails instead of judging old data. */
async function measure(a: Row): Promise<[boolean, string]> {
  const limit = a.threshold!;
  if (a.kind === 'price_above' || a.kind === 'price_below' || a.kind === 'change_24h') {
    const x = await quote(a.asset_id!);
    if (x.provenance.status === 'stale') throw unavailable(x.symbol, ['the price is stale']);
    if (a.kind === 'change_24h') {
      if (x.change_pct === null) throw unavailable(x.symbol, ['no 24 h change']);
      return [Math.abs(x.change_pct) >= limit, `${x.symbol} moved ${signed(x.change_pct, 2)}% (limit ${general(limit, 6)}%). Price ${general(x.price, 8, true)} USD, ${x.provenance.source}.`];
    }
    return [a.kind === 'price_above' ? x.price >= limit : x.price <= limit, `${x.symbol} is at ${general(x.price, 8, true)} USD (limit ${general(limit, 8, true)}), ${x.provenance.source}.`];
  }
  const h = await candles(a.asset_id!, '1d', (await clock()) - 120 * 86400);
  const s = flat(snapshot(h.candles, split(a.asset_id!)[0], '1d')) as Record<string, number | null>;
  const v = s[a.kind === 'volume_ratio' ? 'volume_ratio' : 'atr_pct'];
  if (v === null || v === undefined) throw new Fault(503, 'Not enough data');
  return [v >= limit, a.kind === 'volume_ratio' ? `${a.symbol} volume is ${fixed(v, 1)} times its 20-day average (limit ${general(limit, 6)}).` : `${a.symbol} average daily range is ${fixed(v, 1)}% of its price (limit ${general(limit, 6)}%).`];
}
export type Fired = Pick<AlertEvent, 'title' | 'body' | 'link' | 'id'>;
export async function check(): Promise<Fired[]> {
  const fired: Fired[] = [];
  const set = (id: number, part: Partial<Row>) => save(rows().map((a) => (a.id === id ? { ...a, ...part } : a)));
  const fire = (a: Row, body: string, link: string) => {
    const all = events();
    const e: AlertEvent = { id: (all[0]?.id ?? 0) + 1, ts: now(), kind: a.kind, title: `${a.symbol ?? a.keyword ?? 'Market'}: ${LABELS[a.kind].toLowerCase()}`, body, link, read: 0 };
    write('events', [e, ...all].slice(0, 200));
    set(a.id, { last_fired_at: now(), enabled: a.repeat });
    fired.push(e);
  };
  for (const a of rows().filter((x) => x.enabled)) {
    const cooling = a.last_fired_at !== null && now() - a.last_fired_at < a.cooldown_s;
    try {
      if (a.kind === 'news') {
        if (cooling) continue; // the cursor stays, so stories that arrive meanwhile are reported afterwards
        const stories = (await news.list({ asset: a.asset_id ?? undefined, q: a.keyword ?? undefined, limit: 50 })).stories.filter((s) => s.fetched_at > a.cursor);
        if (!stories.length) continue;
        set(a.id, { cursor: Math.max(...stories.map((s) => s.fetched_at)) });
        const recent = stories.filter((s) => (s.published_at ?? s.fetched_at) > now() - 86400);
        if (recent.length) fire(a, `${recent[0]!.title} (${recent[0]!.source})${recent.length > 1 ? ` (+${recent.length - 1} more)` : ''}`, '/news');
      } else if (a.kind === 'scanner_score') {
        const run = latest();
        if (cooling || !run || run.finished_at <= a.cursor) continue;
        set(a.id, { cursor: run.finished_at });
        const hits = run.results.filter((r) => r.score >= a.threshold! && (!a.asset_id || r.asset.id === a.asset_id) && (r.score_change === null || r.score - r.score_change < a.threshold!));
        if (hits.length) fire(a, `Score at or above ${general(a.threshold!, 6)}: ${hits.slice(0, 5).map((r) => `${r.asset.symbol} ${fixed(r.score, 0)} (${r.direction})`).join(', ')}`, '/scanner');
      } else {
        const [hit, text] = await measure(a);
        const crossed = hit && a.last_state === 0;
        if (crossed && cooling) continue;
        set(a.id, { last_state: Number(hit) });
        if (crossed) fire(a, text, `/asset/${a.asset_id}`);
      }
    } catch {
      /* waits for data */
    }
  }
  return fired;
}
export const can = () => net.live;
