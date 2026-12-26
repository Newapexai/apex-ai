/**
 * The calculations of the PC version, in TypeScript: indicators, risk figures, levels and the snapshot of one asset.
 * golden.json holds results of the Python engine; engine.test.ts checks that this file gives the same ones.
 * A series has NaN while an indicator warms up, and no value uses a later bar.
 */
import type { Candle } from '@/api/types';

export type Arr = number[];
export const last = (x: Arr): number => x[x.length - 1] ?? NaN;
export const finite = (x: number | null | undefined): x is number => typeof x === 'number' && Number.isFinite(x);
export const orNull = (x: number | null | undefined): number | null => (finite(x) ? x : null);
export const round = (x: number, digits: number): number => Number(x.toFixed(digits));
export const mean = (x: Arr): number => x.reduce((a, b) => a + b, 0) / x.length;
/** Standard deviation; `free` is 1 for a sample and 0 for a population. */
export function std(x: Arr, free = 0): number {
  const m = mean(x);
  return Math.sqrt(x.reduce((a, b) => a + (b - m) ** 2, 0) / (x.length - free));
}
const blank = (n: number): Arr => new Array<number>(n).fill(NaN);

function rolling(x: Arr, n: number, f: (from: number, to: number) => number): Arr {
  const out = blank(x.length);
  for (let i = n - 1; i < x.length; i++) out[i] = f(i - n + 1, i + 1);
  return out;
}
export const sma = (x: Arr, n: number): Arr => rolling(x, n, (a, b) => mean(x.slice(a, b)));
export const rollingStd = (x: Arr, n: number): Arr => rolling(x, n, (a, b) => std(x.slice(a, b)));

/** Exponential smoothing, started with the plain average of the first full window. */
function smooth(x: Arr, n: number, alpha: number): Arr {
  const out = blank(x.length);
  const first = x.findIndex((v) => !Number.isNaN(v));
  if (first < 0 || first + n - 1 >= x.length) return out;
  const seed = first + n - 1;
  let value = mean(x.slice(first, seed + 1));
  out[seed] = value;
  for (let i = seed + 1; i < x.length; i++) {
    value += alpha * (x[i]! - value);
    out[i] = value;
  }
  return out;
}
export const ema = (x: Arr, n: number): Arr => smooth(x, n, 2 / (n + 1));
const wilder = (x: Arr, n: number): Arr => smooth(x, n, 1 / n);

export function rsi(c: Arr, n = 14): Arr {
  const delta = c.map((v, i) => (i ? v - c[i - 1]! : NaN));
  const up = wilder(delta.map((d) => (Number.isNaN(d) ? d : Math.max(d, 0))), n);
  const down = wilder(delta.map((d) => (Number.isNaN(d) ? d : Math.max(-d, 0))), n);
  return up.map((u, i) => {
    const total = u + down[i]!;
    return Number.isNaN(total) ? NaN : total > 0 ? (100 * u) / total : 50;
  });
}
export function macd(c: Arr, fast = 12, slow = 26, signal = 9): [Arr, Arr, Arr] {
  const s = ema(c, slow);
  const line = ema(c, fast).map((v, i) => v - s[i]!);
  const sig = ema(line, signal);
  return [line, sig, line.map((v, i) => v - sig[i]!)];
}
export function bollinger(c: Arr, n = 20, width = 2): [Arr, Arr, Arr] {
  const mid = sma(c, n);
  const dev = rollingStd(c, n);
  return [mid.map((m, i) => m - width * dev[i]!), mid, mid.map((m, i) => m + width * dev[i]!)];
}
export const trueRange = (h: Arr, l: Arr, c: Arr): Arr => h.map((v, i) => (i ? Math.max(v - l[i]!, Math.abs(v - c[i - 1]!), Math.abs(l[i]! - c[i - 1]!)) : v - l[i]!));
export const atr = (h: Arr, l: Arr, c: Arr, n = 14): Arr => wilder(trueRange(h, l, c), n);

/** Volume-weighted price: over the last `n` bars, or starting again whenever `session` changes. */
export function vwap(h: Arr, l: Arr, c: Arr, v: Arr, by: { n: number } | { session: Arr }): Arr {
  const pv = [0];
  const vv = [0];
  for (let i = 0; i < c.length; i++) {
    const vol = Number.isNaN(v[i]!) ? 0 : v[i]!;
    pv.push(pv[i]! + ((h[i]! + l[i]! + c[i]!) / 3) * vol);
    vv.push(vv[i]! + vol);
  }
  let from = 0;
  return c.map((_, i) => {
    if ('n' in by) {
      if (i < by.n - 1) return NaN;
      from = i + 1 - by.n;
    } else if (i && by.session[i] !== by.session[i - 1]) from = i;
    const volume = vv[i + 1]! - vv[from]!;
    return volume > 0 ? (pv[i + 1]! - pv[from]!) / volume : NaN;
  });
}
export function obv(c: Arr, v: Arr): Arr {
  let sum = 0;
  return c.map((x, i) => (sum += i ? Math.sign(x - c[i - 1]!) * (Number.isNaN(v[i]!) ? 0 : v[i]!) : 0));
}
/** Lowest low and highest high of the bars before this one, so that this bar can break them. */
export function donchian(h: Arr, l: Arr, n = 20): [Arr, Arr] {
  const lo = rolling(l, n, (a, b) => Math.min(...l.slice(a, b)));
  const hi = rolling(h, n, (a, b) => Math.max(...h.slice(a, b)));
  return [[NaN, ...lo.slice(0, -1)], [NaN, ...hi.slice(0, -1)]];
}
export const roc = (c: Arr, n: number): Arr => c.map((v, i) => (i >= n ? (v / c[i - n]! - 1) * 100 : NaN));

/* ---- risk and return. What cannot be calculated is null, never a made-up zero. ---- */
const PER_YEAR: Record<'crypto' | 'stock', Record<string, number>> = {
  crypto: { '5m': 105120, '15m': 35040, '1h': 8760, '4h': 2190, '1d': 365, '1w': 52 },
  stock: { '5m': 19656, '15m': 6552, '1h': 1764, '4h': 504, '1d': 252, '1w': 52 },
};
export const perYear = (kind: string, interval: string): number => PER_YEAR[kind === 'crypto' || kind === 'dex' ? 'crypto' : 'stock'][interval]!;
export const returns = (p: Arr): Arr => p.slice(1).map((v, i) => v / p[i]! - 1);

export function volatility(p: Arr, year: number, window?: number): number | null {
  let r = p.length > 1 && p.every((x) => x > 0) ? p.slice(1).map((v, i) => Math.log(v) - Math.log(p[i]!)) : [];
  if (window) r = r.slice(-window);
  return r.length >= 5 ? std(r, 1) * Math.sqrt(year) * 100 : null;
}
export function drawdowns(v: Arr): Arr {
  let peak = -Infinity;
  return v.map((x) => (x / (peak = Math.max(peak, x)) - 1) * 100);
}
export function maxDrawdown(v: Arr): { pct: number; current: number } | null {
  if (v.length < 2) return null;
  const dd = drawdowns(v);
  return { pct: Math.min(...dd), current: last(dd) };
}
export function sharpe(r: Arr, year: number): number | null {
  if (r.length < 20) return null;
  const sd = std(r, 1);
  return sd > 1e-12 ? (mean(r) / sd) * Math.sqrt(year) : null;
}
export function sortino(r: Arr, year: number): number | null {
  if (r.length < 20) return null;
  const down = Math.sqrt(mean(r.map((x) => Math.min(x, 0) ** 2)));
  return down > 1e-12 ? (mean(r) / down) * Math.sqrt(year) : null;
}
/** Correlation of returns, not of prices: two rising prices always look correlated. */
export function correlation(a: Arr, b: Arr): number | null {
  const x = returns(a);
  const y = returns(b);
  if (x.length !== y.length || x.length < 20 || std(x) < 1e-12 || std(y) < 1e-12) return null;
  const mx = mean(x);
  const my = mean(y);
  return mean(x.map((v, i) => (v - mx) * (y[i]! - my))) / (std(x) * std(y));
}
/** Linear interpolation between closest ranks, like numpy. */
export function percentile(x: Arr, p: number): number {
  const s = [...x].sort((a, b) => a - b);
  const at = ((s.length - 1) * p) / 100;
  const low = Math.floor(at);
  return s[low]! + (s[Math.min(low + 1, s.length - 1)]! - s[low]!) * (at - low);
}

/* ---- levels and market condition ---- */
interface Group {
  price: number;
  touches: number;
  last_touch: number;
  distance_pct: number;
}
export function supportResistance(h: Arr, l: Arr, c: Arr, limit = 3): { support: Group[]; resistance: Group[] } {
  const price = last(c);
  if (c.length < 20) return { support: [], resistance: [] };
  const range = last(atr(h, l, c));
  const tolerance = (Number.isNaN(range) ? price * 0.01 : range) * 0.5 || price * 0.005;
  const points: [number, number][] = [];
  const span = 3;
  const lows: [number, number][] = [];
  for (let i = span; i < h.length - span; i++) {
    if (h[i] === Math.max(...h.slice(i - span, i + span + 1)) && h[i]! > h[i - 1]!) points.push([h[i]!, i]);
    if (l[i] === Math.min(...l.slice(i - span, i + span + 1)) && l[i]! < l[i - 1]!) lows.push([l[i]!, i]);
  }
  points.push(...lows);
  points.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const groups: [number, number][][] = [];
  for (const p of points) {
    const g = groups[groups.length - 1];
    if (g && p[0] - mean(g.map((x) => x[0])) <= tolerance) g.push(p);
    else groups.push([p]);
  }
  const levels = groups.map((g) => {
    const m = mean(g.map((x) => x[0]));
    return { price: m, touches: g.length, last_touch: Math.max(...g.map((x) => x[1])), distance_pct: (m / price - 1) * 100 };
  });
  const repeated = levels.filter((x) => x.touches >= 2);
  const strong = repeated.length ? repeated : levels;
  return {
    support: strong.filter((x) => x.price < price).sort((a, b) => b.price - a.price).slice(0, limit),
    resistance: strong.filter((x) => x.price > price).sort((a, b) => a.price - b.price).slice(0, limit),
  };
}
export function regime(h: Arr, l: Arr, c: Arr): { trend: string; volatility: string; label: string } {
  if (c.length < 60) return { trend: 'unknown', volatility: 'unknown', label: 'unknown' };
  const a = atr(h, l, c);
  const gap = last(a) > 0 ? (last(ema(c, 20)) - last(ema(c, 50))) / last(a) : 0;
  const trend = gap > 0.5 ? 'up' : gap < -0.5 ? 'down' : 'sideways';
  const ratio = a.map((x, i) => x / c[i]!).filter((x) => !Number.isNaN(x)).slice(-250);
  const rank = mean(ratio.map((x) => (x <= last(ratio) ? 1 : 0)));
  const vol = rank > 0.75 ? 'high' : rank < 0.25 ? 'low' : 'normal';
  return { trend, volatility: vol, label: `${trend} trend, ${vol} volatility` };
}

export interface Snap {
  bars: number;
  interval: string;
  price: number;
  bar_ts: number;
  regime: { trend: string; volatility: string; label: string };
  levels: ReturnType<typeof supportResistance>;
  n: Record<string, number | null>;
}
const NUMBERS = ['sma20', 'sma50', 'sma200', 'ema20', 'ema50'] as const;

/** All measurements of one asset. Only finished bars count, so nothing changes while a bar is forming. */
export function snapshot(candles: Candle[], kind: string, interval: string): Snap | { bars: number } {
  const bars = candles.filter((b) => b.closed);
  if (bars.length < 2) return { bars: bars.length };
  const h = bars.map((b) => b.high);
  const l = bars.map((b) => b.low);
  const c = bars.map((b) => b.close);
  const v = bars.map((b) => b.volume ?? 0);
  const known = bars.filter((b) => b.volume !== null).length;
  const hasVolume = known > bars.length * 0.8 && v.some((x) => x > 0);
  const year = perYear(kind, interval);
  const price = last(c);
  const [line, signal, hist] = macd(c);
  const [lower, middle, upper] = bollinger(c);
  const range = orNull(last(atr(h, l, c)));
  const dd = maxDrawdown(c);
  const average = hasVolume ? orNull(last(sma(v, 20))) : null;
  const band = last(upper) - last(lower);
  const change = (n: number) => (c.length > n ? (price / c[c.length - 1 - n]! - 1) * 100 : null);
  const recent = returns(c.slice(-year - 1));
  const n: Snap['n'] = {
    ...Object.fromEntries(NUMBERS.map((k) => [k, orNull(last((k[0] === 's' ? sma : ema)(c, Number(k.slice(3)))))])),
    rsi14: orNull(last(rsi(c))), macd: orNull(last(line)), macd_signal: orNull(last(signal)), macd_hist: orNull(last(hist)),
    bb_lower: orNull(last(lower)), bb_middle: orNull(last(middle)), bb_upper: orNull(last(upper)), bb_position: finite(band) && band ? (price - last(lower)) / band : null,
    atr14: range, atr_pct: range ? (range / price) * 100 : null, vwap20: hasVolume ? orNull(last(vwap(h, l, c, v, { n: 20 }))) : null,
    volume: hasVolume ? last(v) : null, volume_avg20: average, volume_ratio: average ? last(v) / average : null,
    volatility: volatility(c, year, 30), sharpe: sharpe(recent, year), sortino: sortino(recent, year), max_drawdown: dd?.pct ?? null, drawdown: dd?.current ?? null,
    high: Math.max(...h.slice(-year)), low: Math.min(...l.slice(-year)),
    change_1: change(1), change_7: change(7), change_30: change(30), change_90: change(90), change_365: change(year >= 365 ? 365 : 252),
  };
  return { bars: bars.length, interval, price, bar_ts: bars[bars.length - 1]!.ts, n, regime: regime(h, l, c), levels: supportResistance(h.slice(-250), l.slice(-250), c.slice(-250)) };
}
/** The flat form that the screens and the PC version use. */
export function flat(s: Snap | { bars: number }): Record<string, unknown> & { bars: number } {
  if (!('n' in s)) return s;
  const { n, ...rest } = s;
  return { ...rest, ...n };
}
