/** Loads history, runs a backtest on this phone and keeps the result. */
import type { Backtest, BacktestConfig, BacktestSummary } from '@/api/types';
import { checked, needsVolume, run, warmup, type Series } from './backtest';
import { asset, candles, clock, split, STEP } from './market';
import { now } from './net';
import { drawdowns, perYear } from './quant';
import { read, write } from './store';

const all = () => read<Backtest[]>('backtests', []);
const between = (v: number, low: number, high: number, what: string) => {
  if (!(v >= low && v <= high)) throw new RangeError(`${what} must be between ${low} and ${high}`);
};
export async function backtest(input: BacktestConfig): Promise<Backtest> {
  const strategy = checked(input.strategy);
  const step = STEP[input.interval];
  if (!step) throw new RangeError('Unknown interval');
  const c: BacktestConfig = { ...input, strategy, assets: [...new Set(input.assets)], starting_cash: input.starting_cash ?? 10_000, fee_bps: input.fee_bps ?? 10, slippage_bps: input.slippage_bps ?? 5, position_pct: input.position_pct ?? 100, max_positions: input.max_positions ?? 1 };
  if (!c.assets.length || c.assets.length > 12) throw new RangeError('Choose between 1 and 12 assets');
  if (c.assets.some((a) => split(a)[0] === 'dex')) throw new RangeError('DEX tokens have too little history to backtest');
  between(c.starting_cash, 100, 1e9, 'Starting cash');
  between(c.fee_bps, 0, 500, 'The fee (basis points)');
  between(c.slippage_bps, 0, 500, 'Slippage (basis points)');
  between(c.position_pct, 0.01, 100, 'The size of a position');
  between(c.max_positions, 1, 12, 'The number of positions');
  const end = Math.min(c.end ?? Infinity, await clock());
  if (c.start < 0 || end - c.start < 30 * step) throw new RangeError('The date range must cover at least 30 bars');
  if (((end - c.start) / step) * c.assets.length > 60_000) throw new RangeError('Too much data: use a longer interval, fewer assets or a shorter period');

  const coins = c.assets.filter((a) => a.startsWith('crypto'));
  // Stocks trade on about 5 of 7 days, and only part of each day.
  const stretch = coins.length === c.assets.length ? 1.2 : c.interval === '1d' || c.interval === '1w' ? 1.7 : 6;
  const start = Math.floor(Math.floor(c.start) / step) * step;
  const first = start - Math.floor((warmup(strategy) + 5) * step * stretch);
  const series: Record<string, Series> = {};
  const sources: Backtest['result']['sources'] = [];
  const warnings: string[] = [];
  for (const id of c.assets) {
    const h = await candles(id, c.interval, first);
    const bars = h.candles.filter((b) => b.closed && b.ts <= end);
    const ref = await asset(id);
    const inside = bars.filter((b) => b.ts >= start);
    if (inside.length < 10) throw new RangeError(`${ref.symbol} has only ${inside.length} bars in this period`);
    if (needsVolume(strategy) && inside.some((b) => b.volume === null)) throw new RangeError(`${h.provenance.source} has no volume data for ${ref.symbol}, but the strategy uses volume`);
    const day = (ts: number) => new Date(ts * 1000).toISOString().slice(0, 10);
    if (inside[0]!.ts > start + 7 * Math.max(step, 86400)) warnings.push(`${ref.symbol} history starts on ${day(inside[0]!.ts)}, later than requested.`);
    if (h.provenance.status === 'saved') warnings.push(`${ref.symbol} uses saved history that ends on ${day(inside[inside.length - 1]!.ts)}.`);
    if (h.provenance.status === 'stale') warnings.push(`${ref.symbol} uses stored history; the source could not be reached.`);
    series[id] = { ts: bars.map((b) => b.ts), open: bars.map((b) => b.open), high: bars.map((b) => b.high), low: bars.map((b) => b.low), close: bars.map((b) => b.close), volume: bars.map((b) => b.volume ?? 0) };
    sources.push({ asset_id: id, symbol: ref.symbol, name: ref.name, source: h.provenance.source, note: h.provenance.note, bars: inside.length, from: inside[0]!.ts, to: inside[inside.length - 1]!.ts });
  }
  const out = run(series, strategy, { start, cash: c.starting_cash, fee_bps: c.fee_bps, slippage_bps: c.slippage_bps, position_pct: c.position_pct, max_positions: c.max_positions, per_year: perYear(coins.length ? 'crypto' : 'stock', c.interval) });
  const m = out.metrics;
  if (!m.trades) warnings.unshift('The entry rule never triggered.');
  else if (m.trades < 30) warnings.unshift(`Only ${m.trades} trades. Results from fewer than 30 trades are mostly luck.`);
  warnings.push("These assets were chosen with today's knowledge, which flatters past results (survivorship bias).", 'Trying many settings until one looks good fits the past, not the future.');
  const half = Math.floor(out.equity.length / 2);
  const eq = [c.starting_cash, ...out.equity];
  const bench = [c.starting_cash, ...out.benchmark];
  const gain = (x: number[]) => (x[x.length - 1]! / x[0]! - 1) * 100;
  const n = out.timeline.length;
  const every = Math.max(1, Math.floor(n / 600));
  const [dd, bdd] = [drawdowns(out.equity), drawdowns(out.benchmark)];
  const at = now();
  const made: Backtest = {
    id: Math.max(0, ...all().map((b) => b.id)) + 1, created_at: at, name: strategy.name, config: c,
    result: {
      metrics: m, benchmark_metrics: out.benchmark_metrics,
      halves: [{ label: 'First half', strategy: gain(eq.slice(0, half + 1)), benchmark: gain(bench.slice(0, half + 1)) }, { label: 'Second half', strategy: gain(eq.slice(half)), benchmark: gain(bench.slice(half)) }],
      trades: out.trades, open_at_end: out.open_at_end, sources, warnings, synthetic: false,
      curve: out.timeline.flatMap((ts, i) => (i % every === 0 || i === n - 1 ? [{ ts, equity: out.equity[i]!, benchmark: out.benchmark[i]!, drawdown: dd[i]!, benchmark_drawdown: bdd[i]! }] : [])),
    },
  };
  write('backtests', [made, ...all()].slice(0, 15)); // a phone keeps the last 15, each with its full result
  return made;
}
export const list = (): BacktestSummary[] => all().map((b) => ({ id: b.id, created_at: b.created_at, name: b.name, assets: b.config.assets, interval: b.config.interval, metrics: b.result.metrics }));
export const one = (id: number) => all().find((b) => b.id === id);
export function remove(id: number): boolean {
  const before = all();
  write('backtests', before.filter((b) => b.id !== id));
  return before.some((b) => b.id === id);
}
