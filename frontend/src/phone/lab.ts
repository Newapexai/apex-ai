/** Forecasts that are recorded first and judged later. A recorded forecast never changes; a chain of checksums would show it. */
import type { Horizon, Lab, LabAuto, Prediction, Score } from '@/api/types';
import { candles, quote, settled, split } from './market';
import { Fault, net, now, unavailable } from './net';
import * as q from './quant';
import { read, write } from './store';

const HORIZONS: Record<Horizon, number> = { '24h': 86400, '7d': 7 * 86400, '30d': 30 * 86400 };
const BASELINE = 'rules-v1';
const AUTO: LabAuto = { enabled: true, use_ai: false, horizons: ['24h', '7d'], assets: ['crypto:bitcoin', 'crypto:ethereum', 'crypto:solana'] };
type Row = Prediction & { batch: string; price_as_of: number; synthetic: number; prev_hash: string; price_ts?: number; actual_source?: string };
const COLUMNS = ['created_at', 'due_at', 'author', 'batch', 'asset_id', 'symbol', 'horizon', 'direction', 'expected_return', 'confidence', 'flat_band', 'price', 'price_source', 'price_as_of', 'regime', 'rationale', 'synthetic'] as const;

const rows = () => read<Row[]>('lab', []);
async function checksum(prev: string, r: Pick<Row, (typeof COLUMNS)[number]>): Promise<string> {
  const bytes = new TextEncoder().encode(prev + JSON.stringify(COLUMNS.map((c) => r[c])));
  return [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))].map((b) => b.toString(16).padStart(2, '0')).join('');
}
async function verify(list: Row[]): Promise<Lab['integrity']> {
  let prev = 'genesis';
  for (const r of list) {
    if (r.prev_hash !== prev || r.hash !== (await checksum(prev, r))) return { ok: false, checked: list.length, broken_at: r.id };
    prev = r.hash;
  }
  return { ok: true, checked: list.length, broken_at: null };
}

/** A deliberately simple trend-following rule. */
export function rules(s: Record<'price' | 'ema20' | 'ema50' | 'macd_hist' | 'rsi14', number | null>, sigma: number) {
  const votes: [number, string][] = [];
  if (s.ema50) votes.push([s.price! > s.ema50 ? 1 : -1, 'price against EMA 50']);
  if (s.ema20 && s.ema50) votes.push([s.ema20 > s.ema50 ? 1 : -1, 'EMA 20 against EMA 50']);
  if (s.macd_hist !== null) votes.push([s.macd_hist > 0 ? 1 : -1, 'MACD histogram']);
  if (s.rsi14 !== null && (s.rsi14 > 75 || s.rsi14 < 25)) votes.push([s.rsi14 > 75 ? -1 : 1, 'RSI extreme']);
  const score = votes.reduce((a, [v]) => a + v, 0) / Math.max(votes.length, 1);
  const direction: Prediction['direction'] = score > 0.3 ? 'up' : score < -0.3 ? 'down' : 'flat';
  return {
    author: BASELINE, direction, expected_return: direction === 'flat' ? 0 : q.round(0.25 * sigma * score, 4), confidence: q.round(0.5 + 0.06 * Math.abs(score), 4),
    rationale: `Votes: ${votes.map(([v, name]) => `${name} ${v > 0 ? '+' : '−'}`).join(', ')}`,
  };
}
export async function forecast(id: string, horizon: Horizon): Promise<{ predictions: Prediction[]; ai_error: null }> {
  const [kind] = split(id);
  if (kind === 'dex') throw new RangeError('DEX tokens are too young and too thin for forecasts that can be checked fairly');
  if (!HORIZONS[horizon]) throw new RangeError('Unknown horizon');
  const x = await quote(id);
  if (!net.live) throw new Fault(503, 'A forecast needs a live price to start from. This page shows saved data, so a forecast made here could not be judged fairly.');
  if (x.provenance.status === 'stale' || (x.provenance.status === 'saved' && !settled(x.provenance))) throw unavailable(x.symbol, ['the last price is too old to start a forecast from']);
  const s = q.flat(q.snapshot((await candles(id, '1d', now() - 420 * 86400)).candles, kind, '1d')) as any;
  if (s.bars < 60 || !s.volatility) throw unavailable(x.symbol, ['not enough price history for a forecast']);
  const coin = kind === 'crypto';
  const sigma = s.volatility * Math.sqrt((HORIZONS[horizon] / 86400) * (coin ? 1 : 5 / 7) / (coin ? 365 : 252));
  const at = now();
  const list = rows();
  const base = {
    created_at: at, due_at: at + HORIZONS[horizon], batch: `${id}@${Math.floor(at)}`, asset_id: id, symbol: x.symbol, horizon, flat_band: q.round(Math.max(0.25, 0.25 * sigma), 4), price: x.price, price_source: x.provenance.source,
    price_as_of: x.provenance.as_of ?? x.provenance.fetched_at, regime: s.regime.label, synthetic: 0, ...rules(s, sigma),
  };
  const prev = list[list.length - 1]?.hash ?? 'genesis';
  const row: Row = { ...base, id: (list[list.length - 1]?.id ?? 0) + 1, prev_hash: prev, hash: await checksum(prev, base), resolved_at: null, actual_price: null, actual_return: null, actual_direction: null, correct: null };
  write('lab', [...rows(), row]);
  return { predictions: [row], ai_error: null };
}
/** Compares due forecasts with the first bar that closed at or after their time, never an earlier one. */
export async function resolve(): Promise<number> {
  const list = rows();
  let done = 0;
  for (const p of list) {
    if (p.resolved_at || p.due_at > now()) continue;
    const interval = p.horizon === '30d' ? '1d' : '1h';
    const step = interval === '1d' ? 86400 : 3600;
    const found = await candles(p.asset_id, interval, p.due_at - 3 * step).catch(() => null);
    const bar = found?.candles.find((c) => c.closed && c.ts + step >= p.due_at);
    if (!bar || bar.ts + step > p.due_at + 12 * 86400) continue;
    const actual = (bar.close / p.price - 1) * 100;
    const flat = Math.abs(actual) <= p.flat_band;
    Object.assign(p, {
      resolved_at: now(), actual_price: bar.close, price_ts: bar.ts + step, actual_source: found!.provenance.source, actual_return: actual, actual_direction: flat ? 'flat' : actual > 0 ? 'up' : 'down',
      correct: Number(p.direction === 'flat' ? flat : p.direction === 'up' ? actual > 0 : actual < 0),
    });
    done += 1;
  }
  if (done) write('lab', list);
  return done;
}
export const auto = (): LabAuto => ({ ...AUTO, ...read<Partial<LabAuto>>('lab-auto', {}), use_ai: false });
export const saveAuto = (a: LabAuto) => {
  write('lab-auto', { ...read('lab-auto', {}), ...a });
  return auto();
};
/** Once a day while the app is open, so that a track record builds up. */
export async function runAuto(): Promise<number> {
  const cfg = auto() as LabAuto & { day?: string };
  const today = new Date().toISOString().slice(0, 10);
  if (!cfg.enabled || !net.live || cfg.day === today) return 0;
  let made = 0;
  for (const id of cfg.assets) for (const h of cfg.horizons) made += await forecast(id, h).then((r) => r.predictions.length, () => 0);
  if (made) write('lab-auto', { ...cfg, day: today });
  return made;
}

type Judged = Pick<Prediction, 'expected_return' | 'confidence'> & { actual_return: number | null; correct: number | null };
export function summarise(list: Judged[]): Score {
  const n = list.length;
  if (!n) return { resolved: 0 };
  const hits = list.reduce((a, r) => a + r.correct!, 0);
  const error = q.mean(list.map((r) => Math.abs(r.expected_return - r.actual_return!)));
  const still = q.mean(list.map((r) => Math.abs(r.actual_return!)));
  const z = 1.96;
  const p = hits / n;
  const mid = p + (z * z) / (2 * n);
  const spread = z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n));
  const calibration = ([[0, 0.5], [0.5, 0.55], [0.55, 0.6], [0.6, 0.7], [0.7, 0.8], [0.8, 0.9], [0.9, 1.01]] as const).flatMap(([low, high]) => {
    const inside = list.filter((r) => low <= r.confidence && r.confidence < high);
    return inside.length ? [{ from: low, to: Math.min(high, 1), n: inside.length, said: q.mean(inside.map((r) => r.confidence)), was: inside.reduce((a, r) => a + r.correct!, 0) / inside.length }] : [];
  });
  return {
    resolved: n, accuracy: p, accuracy_low: (mid - spread) / (1 + (z * z) / n), accuracy_high: (mid + spread) / (1 + (z * z) / n), error, error_no_change: still, skill: still ? 1 - error / still : null,
    brier: q.mean(list.map((r) => (r.confidence - r.correct!) ** 2)), calibration, enough: n >= 30,
  };
}
export async function overview(): Promise<Lab> {
  const list = rows();
  const judged = list.filter((r) => r.resolved_at);
  const by = (key: 'symbol' | 'horizon' | 'regime') => [...new Set(judged.map((r) => r[key]))].sort().map((k) => ({ key: k as string, ...summarise(judged.filter((r) => r[key] === k)), calibration: undefined }));
  return {
    authors: list.length ? [{ author: BASELINE, is_ai: false, total: list.length, ...summarise(judged), by: { asset: by('symbol'), horizon: by('horizon'), regime: by('regime') } }] : [],
    pending: list.length - judged.length, integrity: await verify(list), auto: auto(),
  };
}
export const predictions = (limit = 100, before = Infinity): Prediction[] => rows().filter((r) => r.id < before).reverse().slice(0, limit);
