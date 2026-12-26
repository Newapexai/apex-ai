/**
 * Long-only portfolio backtest with the same order of events as backend/apex/backtest/engine.py: an order decided at a close fills at the
 * next open, a stop counts before a target within one bar, and no rule sees its own future.
 */
import type { Catalogue, Condition, Metrics, Operand, Rules, Strategy, Trade } from '@/api/types';
import * as q from './quant';
import rules from './rules.json';

export interface Series {
  ts: number[];
  open: q.Arr;
  high: q.Arr;
  low: q.Arr;
  close: q.Arr;
  volume: q.Arr;
}
export const CATALOGUE = rules.catalogue as unknown as Catalogue;
const spec = (name: string) => CATALOGUE.indicators.find((i) => i.name === name);

const FN: Record<string, (b: Series, p: Record<string, number>) => Record<string, q.Arr>> = {
  sma: (b, p) => ({ value: q.sma(b.close, p.period!) }),
  ema: (b, p) => ({ value: q.ema(b.close, p.period!) }),
  rsi: (b, p) => ({ value: q.rsi(b.close, p.period!) }),
  macd: (b, p) => {
    const [line, signal, histogram] = q.macd(b.close, p.fast!, p.slow!, p.signal!);
    return { line, signal, histogram };
  },
  bollinger: (b, p) => {
    const [lower, middle, upper] = q.bollinger(b.close, p.period!, p.width!);
    return { lower, middle, upper };
  },
  atr: (b, p) => ({ value: q.atr(b.high, b.low, b.close, p.period!) }),
  vwap: (b, p) => ({ value: q.vwap(b.high, b.low, b.close, b.volume, { n: p.period! }) }),
  volume: (b) => ({ value: b.volume }),
  volume_sma: (b, p) => ({ value: q.sma(b.volume, p.period!) }),
  channel: (b, p) => {
    const [low, high] = q.donchian(b.high, b.low, p.period!);
    return { low, high };
  },
  roc: (b, p) => ({ value: q.roc(b.close, p.period!) }),
};

/** Fills in the defaults and refuses settings that make no sense, with a sentence for the user. */
export function checked(s: Strategy): Strategy {
  const operand = (o: Operand): Operand => {
    if (o.kind === 'value' && !Number.isFinite(o.value)) throw new RangeError('Enter a number to compare with');
    if (o.kind !== 'indicator') return o;
    const i = spec(o.name);
    if (!i) throw new RangeError(`Unknown indicator '${o.name}'`);
    const params: Record<string, number> = {};
    for (const p of i.params) {
      const v = o.params[p.name] ?? p.default;
      if (!Number.isInteger(v) || v < p.min || v > p.max) throw new RangeError(`${i.label} ${p.name} must be a whole number between ${p.min} and ${p.max}`);
      params[p.name] = v;
    }
    if (o.name === 'macd' && params.fast! >= params.slow!) throw new RangeError('MACD fast must be shorter than slow');
    return { ...o, params, output: o.output || i.outputs[0]!, multiplier: o.multiplier ?? 1 };
  };
  const side = (r: Rules | undefined, match: Rules['match']): Rules => ({ match: r?.match ?? match, conditions: (r?.conditions ?? []).map((c) => ({ ...c, left: operand(c.left), right: operand(c.right) })) });
  const out = { ...s, entry: side(s.entry, 'all'), exit: side(s.exit, 'any') };
  if (!s.name?.trim()) throw new RangeError('Give the strategy a name');
  if (!out.entry.conditions.length) throw new RangeError('Add at least one entry condition');
  for (const [key, label, max] of [['stop_loss_pct', 'Stop loss', 100], ['trailing_stop_pct', 'Trailing stop', 100], ['take_profit_pct', 'Take profit', 10000], ['max_bars', 'Time limit', 5000]] as const)
    if (s[key] != null && !(s[key]! > 0 && s[key]! <= max)) throw new RangeError(`${label} must be between 0 and ${max}`);
  if (!(out.exit.conditions.length || s.stop_loss_pct || s.take_profit_pct || s.trailing_stop_pct || s.max_bars)) throw new RangeError('Add a way to exit: a condition, stop, target or time limit');
  return out;
}
const operands = (s: Strategy) => [...s.entry.conditions, ...s.exit.conditions].flatMap((c) => [c.left, c.right]).filter((o) => o.kind === 'indicator');
export const needsVolume = (s: Strategy) => operands(s).some((o) => ['vwap', 'volume', 'volume_sma'].includes(o.name));
/** Bars needed before the first signal. Exponential averages need several periods before their starting value stops mattering. */
export const warmup = (s: Strategy) => Math.max(2, ...operands(s).map((o) => Math.max(0, ...Object.values(o.params)) * (['ema', 'rsi', 'macd', 'atr'].includes(o.name) ? 4 : 1) + 2));

/** True where the rules hold at the close of a bar. Unknown (warm-up) counts as false. */
export function signals(r: Rules, b: Series): boolean[] {
  const n = b.close.length;
  if (!r.conditions.length) return new Array<boolean>(n).fill(false);
  const cache = new Map<string, Record<string, q.Arr>>();
  const values = (o: Operand): ((i: number) => number) => {
    if (o.kind === 'value') return () => o.value;
    if (o.kind === 'price') return (i) => b[o.field][i]!;
    const key = o.name + JSON.stringify(o.params);
    if (!cache.has(key)) cache.set(key, FN[o.name]!(b, o.params));
    const x = cache.get(key)![o.output]!;
    return (i) => x[i]! * o.multiplier;
  };
  const tests = r.conditions.map((c: Condition) => {
    const left = values(c.left);
    const right = values(c.right);
    const known = (i: number) => i >= 0 && Number.isFinite(left(i)) && Number.isFinite(right(i));
    const holds = (i: number) => (c.op.endsWith('above') ? left(i) > right(i) : left(i) < right(i));
    return c.op.startsWith('crosses') ? (i: number) => known(i) && known(i - 1) && holds(i) && !holds(i - 1) : (i: number) => known(i) && holds(i);
  });
  return Array.from({ length: n }, (_, i) => (r.match === 'all' ? tests.every((t) => t(i)) : tests.some((t) => t(i))));
}

type Deal = Trade & { quantity: number; cost: number; proceeds: number };
interface Holding {
  trade: Deal;
  peak: number;
  stop: number | null;
  target: number | null;
}
export interface Run {
  start: number;
  cash: number;
  fee_bps: number;
  slippage_bps: number;
  position_pct: number;
  max_positions: number;
  per_year: number;
}
export function run(series: Record<string, Series>, s: Strategy, a: Run) {
  const fee = a.fee_bps / 1e4;
  const slip = a.slippage_bps / 1e4;
  const names = Object.keys(series);
  const entry = Object.fromEntries(names.map((n) => [n, signals(s.entry, series[n]!)]));
  const leave = Object.fromEntries(names.map((n) => [n, signals(s.exit, series[n]!)]));
  const index = Object.fromEntries(names.map((n) => [n, new Map(series[n]!.ts.map((t, i) => [t, i]))]));
  const timeline = [...new Set(names.flatMap((n) => series[n]!.ts.filter((t) => t >= a.start)))].sort((x, y) => x - y);
  const holdings = new Map<string, Holding>();
  const toBuy = new Map<string, number>();
  const toSell = new Set<string>();
  const close: Record<string, number> = {};
  const trades: Deal[] = [];
  const curve: number[] = [];
  const exposure: number[] = [];
  let cash = a.cash;
  const worth = () => [...holdings].reduce((sum, [n, h]) => sum + h.trade.quantity * close[n]!, 0);
  const end = (n: string, price: number, ts: number, reason: string) => {
    const t = holdings.get(n)!.trade;
    holdings.delete(n);
    t.proceeds = price * t.quantity * (1 - fee);
    Object.assign(t, { exit_ts: ts, exit_price: price, reason, pnl: t.proceeds - t.cost, return_pct: (t.proceeds / t.cost - 1) * 100 });
    cash += t.proceeds;
    trades.push(t);
  };
  for (const ts of timeline) {
    const present = names.filter((n) => index[n]!.has(ts)).map((n) => [n, index[n]!.get(ts)!] as const);
    for (const [n, i] of present) if (toSell.delete(n) && holdings.has(n)) end(n, series[n]!.open[i]! * (1 - slip), ts, 'exit rule');
    const equity = cash + worth();
    for (const [n, i] of present) {
      const decided = toBuy.get(n);
      if (decided === undefined) continue;
      toBuy.delete(n);
      if (holdings.has(n) || holdings.size >= a.max_positions) continue;
      const price = series[n]!.open[i]! * (1 + slip);
      const budget = Math.min((equity * a.position_pct) / 100, cash);
      if (budget < 1e-6 * a.cash) continue;
      cash -= budget;
      const trade: Deal = { asset_id: n, entry_ts: ts, entry_price: price, signal_ts: decided, quantity: budget / (price * (1 + fee)), cost: budget, proceeds: 0, exit_ts: 0, exit_price: 0, pnl: 0, return_pct: 0, bars: 0, reason: '' };
      holdings.set(n, { trade, peak: price, stop: s.stop_loss_pct ? price * (1 - s.stop_loss_pct / 100) : null, target: s.take_profit_pct ? price * (1 + s.take_profit_pct / 100) : null });
    }
    for (const [n, i] of present) {
      const b = series[n]!;
      const h = holdings.get(n);
      close[n] = b.close[i]!;
      if (!h) continue;
      h.trade.bars += 1;
      let stop = h.stop;
      let why = 'stop loss';
      if (s.trailing_stop_pct) {
        const trail = h.peak * (1 - s.trailing_stop_pct / 100);
        if (stop === null || trail > stop) [stop, why] = [trail, 'trailing stop'];
      }
      if (stop !== null && b.low[i]! <= stop) end(n, Math.min(b.open[i]!, stop) * (1 - slip), ts, why);
      else if (h.target !== null && b.high[i]! >= h.target) end(n, Math.max(b.open[i]!, h.target), ts, 'take profit');
      else h.peak = Math.max(h.peak, b.high[i]!);
    }
    for (const [n, i] of present) {
      const h = holdings.get(n);
      if (h && (leave[n]![i] || (s.max_bars && h.trade.bars >= s.max_bars))) toSell.add(n);
      else if (!h && entry[n]![i]) toBuy.set(n, ts);
    }
    const invested = worth();
    curve.push(cash + invested);
    exposure.push(cash + invested > 0 ? invested / (cash + invested) : 0);
  }
  const open = holdings.size;
  for (const n of [...holdings.keys()]) end(n, close[n]! * (1 - slip), timeline[timeline.length - 1]!, 'end of test');
  if (curve.length) curve[curve.length - 1] = cash;
  const bench = benchmark(series, timeline, a.cash, fee, slip);
  return { timeline, equity: curve, benchmark: bench, trades, open_at_end: open, metrics: metrics(curve, trades, a.cash, a.per_year, exposure), benchmark_metrics: metrics(bench, [], a.cash, a.per_year, null) };
}

/** Equal amounts in every asset, bought at its first open in the test and held, with the same costs. */
function benchmark(series: Record<string, Series>, timeline: number[], cash: number, fee: number, slip: number): number[] {
  const all = Object.values(series);
  const share = cash / all.length;
  const total = timeline.map(() => 0);
  for (const b of all) {
    let at = b.ts.findIndex((t) => t >= timeline[0]!);
    const first = at;
    const quantity = first < 0 ? 0 : share / (b.open[first]! * (1 + slip) * (1 + fee));
    timeline.forEach((t, k) => {
      while (at >= 0 && at + 1 < b.ts.length && b.ts[at + 1]! <= t) at += 1;
      const held = first >= 0 && b.ts[at]! <= t;
      const value = !held ? share : quantity * b.close[at]! * (k === timeline.length - 1 ? (1 - slip) * (1 - fee) : 1);
      total[k]! += value;
    });
  }
  return total;
}
function metrics(equity: number[], trades: Deal[], initial: number, year: number, exposure: number[] | null): Metrics {
  const full = [initial, ...equity];
  const rets = q.returns(full);
  const final = q.last(full);
  const years = equity.length / year;
  const wins = trades.filter((t) => t.pnl > 0);
  const losses = trades.filter((t) => t.pnl <= 0);
  const lost = -losses.reduce((a, t) => a + t.pnl, 0);
  const average = (x: number[]) => (x.length ? q.mean(x) : null);
  return {
    final, total_return: (final / initial - 1) * 100, annual_return: years >= 0.25 && final > 0 ? ((final / initial) ** (1 / years) - 1) * 100 : null,
    max_drawdown: q.maxDrawdown(full)?.pct ?? 0, volatility: rets.length > 20 ? q.std(rets, 1) * Math.sqrt(year) * 100 : null,
    sharpe: rets.length >= 60 ? q.sharpe(rets, year) : null, sortino: rets.length >= 60 ? q.sortino(rets, year) : null, trades: trades.length,
    win_rate: trades.length ? (wins.length / trades.length) * 100 : null, average_return: average(trades.map((t) => t.return_pct)), average_win: average(wins.map((t) => t.return_pct)),
    average_loss: average(losses.map((t) => t.return_pct)), profit_factor: lost > 0 ? wins.reduce((a, t) => a + t.pnl, 0) / lost : null, average_bars: average(trades.map((t) => t.bars)),
    exposure: exposure?.length ? q.mean(exposure) * 100 : null,
  };
}
