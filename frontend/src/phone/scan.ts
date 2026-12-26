/** The scanner's eight factors. It measures how unusual an asset is right now and does not forecast. Same rules as backend/apex/scanner/engine.py. */
import type { Candle, Factor, Scan } from '@/api/types';
import * as q from './quant';
import rules from './rules.json';
import { fixed, general, signed } from './text';

type Key = keyof typeof rules.scanner;
export type Weights = Partial<Record<string, { weight: number; threshold: number }>>;
export const DEFAULTS = rules.scanner as Record<string, { weight: number; threshold: number; label: string; help: string }>;
type Part = Partial<Omit<Factor, 'key' | 'label'>> & { value?: number | null; unit?: string; threshold?: number | null };

const ramp = (value: number, start: number, full: number) => Math.min(1, Math.max(0, (value - start) / (full - start)));
const side = (x: number): Factor['direction'] => (x > 0 ? 'up' : x < 0 ? 'down' : 'neutral');
const none = (text: string): Part => ({ available: false, text });

function momentum(c: q.Arr, limit: number): Part {
  const five = q.roc(c, 5);
  const past = five.slice(-126, -1).filter(Number.isFinite);
  if (past.length < 30 || q.std(past) === 0) return none('Not enough history');
  const z = (q.last(five) - q.mean(past)) / q.std(past);
  const strength = ramp(Math.abs(z), limit, limit * 2);
  return {
    strength, direction: strength ? side(z) : 'neutral', value: z, unit: 'σ', threshold: limit,
    text: `5-day move of ${signed(q.last(five), 1)}% is ${fixed(Math.abs(z), 1)} standard deviations from its usual size; RSI is ${fixed(q.last(q.rsi(c)), 0)}`,
  };
}
function volume(c: q.Arr, v: q.Arr | null, limit: number): Part {
  if (!v) return none('This source has no volume data');
  const usual = q.mean(v.slice(-21, -1));
  if (usual <= 0) return none('No usual volume to compare with');
  const ratio = q.last(v) / usual;
  const move = (q.last(c) / c[c.length - 2]! - 1) * 100;
  const strength = ramp(ratio, limit, limit * 2.5);
  return { strength, direction: strength ? side(move) : 'neutral', value: ratio, unit: 'x', threshold: limit, text: `Volume is ${fixed(ratio, 1)} times its 20-day average on a ${signed(move, 1)}% day` };
}
function breakout(h: q.Arr, l: q.Arr, c: q.Arr, days: number): Part {
  const n = Math.trunc(days);
  const [low, high] = q.donchian(h, l, n).map(q.last) as [number, number];
  const a = q.last(q.atr(h, l, c));
  if (!Number.isFinite(high) || !Number.isFinite(a) || a <= 0) return none('Not enough history');
  const above = (q.last(c) - high) / a;
  const below = (low - q.last(c)) / a;
  const up = above > below;
  if (above > 0 || below > 0) {
    const size = up ? above : below;
    return {
      strength: 0.6 + 0.4 * ramp(size, 0, 1), direction: up ? 'up' : 'down', value: size, unit: 'ATR', threshold: 0,
      text: `Closed ${up ? 'above' : 'below'} its ${n}-day range (${general(up ? high : low, 6)}) by ${fixed(size, 1)} ATR`,
    };
  }
  const near = Math.max(above, below);
  const strength = 0.4 * ramp(near, -0.5, 0);
  return { strength, direction: strength ? (up ? 'up' : 'down') : 'neutral', value: near, unit: 'ATR', threshold: 0, text: `${fixed(Math.abs(near), 1)} ATR away from its ${n}-day ${up ? 'high' : 'low'}` };
}
function trend(h: q.Arr, l: q.Arr, c: q.Arr, window: number): Part {
  const slow = q.ema(c, 50);
  const gap = q.ema(c, 20).map((x, i) => x - slow[i]!);
  const a = q.last(q.atr(h, l, c));
  const hist = q.macd(c)[2];
  if (!Number.isFinite(gap[gap.length - 2]) || !Number.isFinite(hist[hist.length - 2])) return none('Not enough history');
  const n = Math.trunc(window);
  const tail = gap.slice(-n - 1);
  const recent = tail.map(Math.sign);
  let crossed = -1;
  for (let i = 0; i + 1 < recent.length; i++) if (recent[i + 1] !== recent[i]) crossed = i;
  if (crossed >= 0 && tail.every(Number.isFinite)) {
    const ago = recent.length - 2 - crossed;
    const to = side(q.last(gap));
    const when = ago === 0 ? 'on the last bar' : ago === 1 ? 'one bar ago' : `${ago} bars ago`;
    // In a sideways market the averages touch all the time. The cross counts only if a real trend came before it.
    const before = gap.slice(-60, -n - 1).map(Math.abs).filter(Number.isFinite);
    const real = a > 0 && before.length ? ramp(Math.max(...before) / a, 0.4, 1.2) : 0;
    return {
      strength: (1 - (0.5 * ago) / Math.max(n, 1)) * real, direction: real ? to : 'neutral', value: ago, unit: 'bars', threshold: window,
      text: `20-day EMA crossed ${to === 'up' ? 'above' : 'below'} the 50-day EMA ${when}${real > 0.3 ? '' : ', but there was no clear trend before it'}`,
    };
  }
  if (Math.sign(q.last(hist)) !== Math.sign(hist[hist.length - 2]!)) {
    const to = side(q.last(hist));
    return { strength: 0.45, direction: to, value: 0, unit: 'bars', threshold: window, text: `MACD histogram turned ${to === 'up' ? 'positive' : 'negative'} on the last bar` };
  }
  return { value: null, threshold: window, text: `No EMA cross in the last ${n} bars` };
}
function volatility(h: q.Arr, l: q.Arr, c: q.Arr, limit: number): Part {
  const tr = q.trueRange(h, l, c).map((x, i) => x / c[i]!);
  const usual = q.mean(tr.slice(-65, -5));
  if (!(usual > 0)) return none('No usual range to compare with');
  const ratio = q.mean(tr.slice(-5)) / usual;
  return { strength: ramp(ratio, limit, limit * 1.8), value: ratio, unit: 'x', threshold: limit, text: `Daily range over 5 days is ${fixed(ratio, 1)} times the 60-day norm` };
}
function divergence(c: q.Arr, v: q.Arr | null, window: number): Part {
  if (!v) return none('This source has no volume data');
  const n = Math.trunc(window);
  const change = (q.last(c) / c[c.length - 1 - n]! - 1) * 100;
  const o = q.obv(c, v);
  const total = v.slice(-n).reduce((a, b) => a + b, 0);
  if (total <= 0) return none('No volume in the window');
  const net = (q.last(o) - o[o.length - 1 - n]!) / total;
  const usual = q.std(q.roc(c, n).slice(-90));
  const opposite = change * net < 0 && Math.abs(change) > 0.5 * usual;
  const strength = opposite ? ramp(Math.abs(net), 0.1, 0.5) : 0;
  return {
    strength, direction: !strength ? 'neutral' : change > 0 ? 'down' : 'up', value: net * 100, unit: '%', threshold: 10,
    text: `Price ${signed(change, 1)}% in ${n} bars while net volume flow is ${signed(net * 100, 0)}%${strength ? ', which disagrees with the move' : ''}`,
  };
}
function liquidity(v: q.Arr | null, limit: number): Part {
  if (!v) return none('This source has no volume data');
  const usual = q.mean(v.slice(-35, -5));
  if (usual <= 0) return none('No usual volume to compare with');
  const fall = (1 - q.mean(v.slice(-5)) / usual) * 100;
  const text = `5-day volume is ${fixed(Math.abs(fall), 0)}% ${fall > 0 ? 'below' : 'above'} the month before`;
  return { strength: ramp(fall, limit, 80), value: fall, unit: '%', threshold: limit, text: fall > limit ? `${text}; exits may get harder` : text };
}
function market(change: number, breadth: number | null, limit: number): Part {
  if (breadth === null) return none('Too few assets to measure the whole market');
  const share = Math.max(breadth, 100 - breadth);
  const to = breadth >= 50 ? 'up' : 'down';
  const same = side(change) === to;
  const strength = same ? ramp(share, limit, 95) : 0;
  return {
    strength, direction: strength ? to : 'neutral', value: share, unit: '%', threshold: limit,
    text: same ? `${fixed(share, 0)}% of the scanned market moved ${to} with it` : `${fixed(share, 0)}% of the market moved the other way`,
  };
}

/** Score one asset, or null with too little history. `breadth` is the share of assets of the same kind that rose, in percent. */
export function score(candles: Candle[], breadth: number | null, custom: Weights = {}): (Scan & { bar_ts: number }) | null {
  const bars = candles.filter((b) => b.closed);
  if (bars.length < 60) return null;
  const cfg = Object.fromEntries(Object.entries(DEFAULTS).map(([k, d]) => [k, { weight: d.weight, threshold: d.threshold, ...custom[k] }])) as Record<Key, { weight: number; threshold: number }>;
  const h = bars.map((b) => b.high);
  const l = bars.map((b) => b.low);
  const c = bars.map((b) => b.close);
  const gaps = bars.slice(-90).some((b) => b.volume === null) || !bars.slice(-20).some((b) => b.volume);
  const v = gaps ? null : bars.map((b) => b.volume ?? 0);
  const change = (q.last(c) / c[c.length - 2]! - 1) * 100;
  const parts: Record<Key, Part> = {
    momentum: momentum(c, cfg.momentum.threshold), volume: volume(c, v, cfg.volume.threshold), breakout: breakout(h, l, c, cfg.breakout.threshold),
    trend: trend(h, l, c, cfg.trend.threshold), volatility: volatility(h, l, c, cfg.volatility.threshold), divergence: divergence(c, v, cfg.divergence.threshold),
    liquidity: liquidity(v, cfg.liquidity.threshold), market: market(change, breadth, cfg.market.threshold),
  };
  const total = Object.values(cfg).reduce((a, x) => a + Math.max(0, x.weight), 0);
  const factors = Object.entries(parts).map(([key, p]) => {
    const strength = p.strength ?? 0;
    const weight = total ? q.round((Math.max(0, cfg[key as Key].weight) / total) * 100, 2) : 0;
    return { available: true, direction: 'neutral' as const, text: '', ...p, key, label: DEFAULTS[key]!.label, weight, points: q.round(weight * strength, 1), strength: q.round(strength, 4) };
  });
  const push = factors.reduce((a, f) => a + f.points * (f.direction === 'up' ? 1 : f.direction === 'down' ? -1 : 0), 0);
  const points = q.round(factors.reduce((a, f) => a + f.points, 0), 1);
  const edge = Math.max(3, points * 0.2);
  return {
    score: points, max_score: q.round(factors.reduce((a, f) => a + (f.available ? f.weight : 0), 0), 1), direction: push > edge ? 'up' : push < -edge ? 'down' : 'mixed',
    price: q.last(c), change_1d: change, bar_ts: bars[bars.length - 1]!.ts, factors: factors.sort((a, b) => b.points - a.points),
  };
}
