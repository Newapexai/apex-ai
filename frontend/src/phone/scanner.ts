/** Runs the scanner on this phone, over the daily history of about 100 assets. */
import type { Candle, Provenance, Scan, ScannerConfig, ScanRow, ScanRun } from '@/api/types';
import { asset, candles, clock, scanList, split } from './market';
import { net, now } from './net';
import { round } from './quant';
import { DEFAULTS, score, type Weights } from './scan';
import { read, write } from './store';

export const progress = { running: false, done: 0, total: 0 };
const HISTORY = 200 * 86400;
let runs: { latest: ScanRun; before: Record<string, number> } | null = read('scan-run', null);
const custom = () => read<Weights>('scanner', {});
const group = (id: string) => (id.startsWith('crypto') ? 'crypto' : 'stock');

export const config = (): ScannerConfig => Object.fromEntries(Object.entries(DEFAULTS).map(([k, d]) => [k, { weight: d.weight, threshold: d.threshold, ...custom()[k], label: d.label, help: d.help, default: { weight: d.weight, threshold: d.threshold } }]));
export function saveConfig(factors: Weights): ScannerConfig {
  for (const [k, v] of Object.entries(factors)) {
    if (!DEFAULTS[k] || !v) throw new RangeError(`Unknown factor: ${k}`);
    if (!(v.weight >= 0 && v.weight <= 100) || !(v.threshold > 0 && v.threshold <= 1000)) throw new RangeError(`${DEFAULTS[k]!.label}: use a weight from 0 to 100 and a threshold above 0`);
    if (['breakout', 'trend', 'divergence'].includes(k) && !(v.threshold >= 2 && v.threshold <= 50)) throw new RangeError(`${DEFAULTS[k]!.label}: use between 2 and 50 bars`);
  }
  if (Object.keys(DEFAULTS).every((k) => (factors[k]?.weight ?? DEFAULTS[k]!.weight) <= 0)) throw new RangeError('At least one weight must be above zero');
  write('scanner', Object.fromEntries(Object.entries(factors).map(([k, v]) => [k, { weight: v!.weight, threshold: v!.threshold }])));
  return config();
}
export async function run(done: () => void): Promise<void> {
  if (progress.running) return;
  const started = now();
  Object.assign(progress, { running: true, done: 0, total: 0 });
  try {
    const ids = await scanList();
    progress.total = ids.length;
    const start = (await clock()) - HISTORY;
    const loaded: { id: string; candles: Candle[]; source: string; as_of: number }[] = [];
    const queue = [...ids];
    await Promise.all(Array.from({ length: net.live ? 4 : 12 }, async () => {
      for (let id = queue.shift(); id; id = queue.shift()) {
        const h = await candles(id, '1d', start, true).catch(() => null);
        if (h && h.provenance.status !== 'stale') loaded.push({ id, candles: h.candles, source: h.provenance.source, as_of: h.provenance.fetched_at });
        progress.done += 1;
      }
    }));
    const breadth: Record<string, number> = {};
    for (const kind of ['crypto', 'stock']) {
      const pairs = loaded.filter((l) => group(l.id) === kind).map((l) => l.candles.filter((c) => c.closed).slice(-2)).filter((c) => c.length === 2);
      if (pairs.length >= 10) breadth[kind] = (pairs.filter(([a, b]) => b!.close > a!.close).length / pairs.length) * 100;
    }
    const before = Object.fromEntries((runs?.latest.results ?? []).map((r) => [r.asset.id, r.score]));
    const results: ScanRow[] = [];
    for (const l of loaded) {
      const s = score(l.candles, breadth[group(l.id)] ?? null, custom());
      if (s) results.push({ ...s, asset: await asset(l.id), source: l.source, score_change: l.id in before ? round(s.score - before[l.id]!, 1) : null });
    }
    results.sort((a, b) => b.score - a.score);
    const id = (runs?.latest.run_id ?? 0) + 1;
    runs = { before, latest: { run_id: id, started_at: started, finished_at: now(), scanned: results.length, requested: ids.length, breadth, results, synthetic: false } };
    write('scan-run', { ...runs, latest: { ...runs.latest, results: results.slice(0, 140) } });
  } finally {
    progress.running = false;
    done();
  }
}
export const latest = (): ScanRun | null => runs?.latest ?? null;
/** Scores one asset now, with the market breadth of the last full scan. */
export async function explain(id: string): Promise<(Scan & { provenance: Provenance }) | null> {
  const [kind] = split(id);
  const h = await candles(id, '1d', (await clock()) - HISTORY);
  const s = score(h.candles, kind === 'dex' ? null : (latest()?.breadth[kind === 'crypto' ? 'crypto' : 'stock'] ?? null), custom());
  return s && { ...s, provenance: h.provenance };
}
