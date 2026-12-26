/** The phone calculates by itself, so its results must equal those of the Python version. scripts/phone_rules.py wrote the expected values. */
import { describe, expect, it } from 'vitest';
import type { Candle } from '@/api/types';
import golden from './golden.json';
import * as bt from './backtest';
import { dec, num, str } from './decimal';
import { lastSettled, marketStatus } from './hours';
import { rules as forecast, summarise } from './lab';
import { execute } from './ledger';
import { assess } from './memes';
import { classify, findAssets, rejoin, titleWords } from './news';
import * as q from './quant';
import { score } from './scan';

type Bars = number[][];
const g = golden as any;
const bars = (name: string): Candle[] => (g.bars[name] as Bars).map((b) => ({ ts: b[0]!, open: b[1]!, high: b[2]!, low: b[3]!, close: b[4]!, volume: b[5] ?? null, closed: true }));

/** Numbers may differ in the last digits, everything else has to be equal. */
export function same(actual: any, expected: any, path = '', rel = 1e-6): void {
  if (typeof expected === 'number' && typeof actual === 'number') {
    const room = Math.max(1e-6, Math.abs(expected) * rel);
    if (Math.abs(actual - expected) > room) expect.fail(`${path}: ${actual} instead of ${expected}`);
  } else if (Array.isArray(expected)) {
    if (!Array.isArray(actual) || actual.length !== expected.length) expect.fail(`${path}: ${JSON.stringify(actual)?.slice(0, 200)} instead of ${JSON.stringify(expected).slice(0, 200)}`);
    expected.forEach((e, i) => same(actual[i], e, `${path}[${i}]`, rel));
  } else if (expected && typeof expected === 'object') {
    if (!actual || typeof actual !== 'object') expect.fail(`${path}: ${actual} instead of an object`);
    for (const k of Object.keys(expected)) same(actual[k], expected[k], `${path}.${k}`, rel);
  } else if ((actual ?? null) !== (expected ?? null) && !(expected === '' && actual === undefined)) expect.fail(`${path}: ${JSON.stringify(actual)} instead of ${JSON.stringify(expected)}`);
}
const cols = (name: string) => {
  const b = bars(name);
  return { ts: b.map((x) => x.ts), open: b.map((x) => x.open), high: b.map((x) => x.high), low: b.map((x) => x.low), close: b.map((x) => x.close), volume: b.map((x) => x.volume ?? 0) };
};

describe('the phone calculates what the PC version calculates', () => {
  it('indicators', () => {
    const { high: h, low: l, close: c, volume: v, ts } = cols('A');
    const [macd, signal, hist] = q.macd(c);
    const [lower, , upper] = q.bollinger(c);
    const [dlow, dhigh] = q.donchian(h, l);
    const mine: Record<string, q.Arr> = {
      sma20: q.sma(c, 20), ema50: q.ema(c, 50), rsi: q.rsi(c), macd, signal, hist, lower, upper, atr: q.atr(h, l, c), vwap: q.vwap(h, l, c, v, { n: 20 }), obv: q.obv(c, v), roc: q.roc(c, 10), dlow, dhigh,
      session: q.vwap(h, l, c, v, { session: ts.map((t) => Math.floor(t / 604800)) }),
    };
    const at = [0, 13, 14, 19, 20, 33, 49, 50, 200, 419];
    for (const [name, expected] of Object.entries(g.indicators)) same(at.map((i) => q.orNull(mine[name]![i])), expected, name);
  });
  it.each(Object.keys(g.snapshot))('snapshot %s', (key) => {
    const [name, kind] = key.split(':') as [string, string];
    same(q.flat(q.snapshot(bars(name), kind, '1d')), g.snapshot[key], key);
  });
  it.each(Object.keys(g.scan))('scanner %s', (key) => {
    if (key === 'novolume') return same(score(bars('A').map((c) => ({ ...c, volume: null })), 50), g.scan[key], key);
    const [name, n, breadth] = key.split(':') as [string, string, string];
    same(score(bars(name).slice(0, Number(n)), breadth === 'None' ? null : Number(breadth)), g.scan[key], key);
  });
  it('correlation', () => same(q.correlation(cols('A').close.slice(0, 300), cols('C').close), g.correlation));
  it.each(g.backtests.map((b: any) => b.key) as string[])('backtest %s', (key) => {
    const b = g.backtests.find((x: any) => x.key === key);
    const strategy = bt.checked(bt.CATALOGUE.presets.find((p) => p.key === key)!.strategy);
    expect(bt.warmup(strategy)).toBe(b.warmup);
    const out = bt.run(Object.fromEntries(b.assets.map((a: string) => [a, cols(a)])), strategy, b.args);
    same(out.metrics, b.metrics, 'metrics');
    same(out.benchmark_metrics, b.benchmark_metrics, 'benchmark');
    expect(out.trades.length).toBe(b.trades);
    same(out.trades[out.trades.length - 1], b.last, 'last trade');
    same(out.equity.filter((_: number, i: number) => i % 25 === 0), b.equity, 'equity');
    same(out.benchmark.filter((_: number, i: number) => i % 25 === 0), b.benchmark, 'benchmark curve');
  });
  it('order fills', () => {
    for (const e of g.executions) {
      const [side, quote, quantity, volume, pool, limit] = e.args;
      const out = execute(side, dec(quote), dec(quantity), { fee_bps: 10, slippage_bps: 5, size_impact: true }, volume && dec(volume), pool && dec(pool), limit && dec(limit));
      same([num(out.price), str(out.gross), str(out.fee), str(out.slippage)], [Number(e.price), str(dec(e.gross)), str(dec(e.fee)), str(dec(e.slippage))], JSON.stringify(e.args), 1e-12);
    }
  });
  it('token checks', () => g.memes.cases.forEach((c: any, i: number) => same(assess(c.pair, g.memes.now, c.history), c.result, `case ${i}`)));
  it('news labels', () => {
    for (const n of g.news) {
      const assets = findAssets(n.title);
      expect([...assets].sort(), n.title).toEqual([...n.assets].sort());
      const { topics, relevance } = classify(n.title, '', assets);
      expect([topics, relevance], n.title).toEqual(n.class);
      expect([...titleWords(n.title)].sort(), n.title).toEqual(n.words);
    }
    for (const [from, to] of g.rejoin) expect(rejoin(from)).toBe(to);
  });
  it('market hours', () => {
    for (const [ts, status, settled] of g.hours) {
      same(marketStatus(ts), status, String(ts));
      expect(lastSettled(ts), String(ts)).toBe(settled);
    }
  });
  it('forecasts', () => {
    same(summarise(g.lab.rows), g.lab.summary);
    for (const name of Object.keys(g.lab.rules)) same(forecast(q.flat(q.snapshot(bars(name), 'crypto', '1d')) as any, 6), g.lab.rules[name], name);
  });
});
