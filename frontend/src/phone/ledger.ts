/** Accounting of the simulated account: average cost with buying fees included. Same rules as backend/apex/paper/ledger.py. */
import type { Fill, Performance } from '@/api/types';
import { abs, dec, div, money, mul, num, str, units, ZERO, type Dec } from './decimal';

/** The order cannot be accepted. The message is shown to the user. */
export class OrderError extends Error {}
export interface Costs {
  fee_bps: number;
  slippage_bps: number;
  size_impact: boolean;
}
export interface Execution {
  price: Dec;
  quantity: Dec;
  gross: Dec;
  fee: Dec;
  slippage: Dec;
  slippage_pct: number;
}
const BPS = dec(10_000);
const HUNDRED = dec(100);

/** Extra price movement caused by the order itself. A pool follows its formula; for order books 1% of daily volume costs about 0.1%. */
function impact(notional: Dec, volume: Dec | null, pool: Dec | null): Dec {
  if (pool && pool > 0n) return div(notional, pool / 2n);
  if (volume && volume > 0n) return dec(Math.sqrt(num(div(notional, volume))) / 100);
  return ZERO;
}
export function execute(side: 'buy' | 'sell', quote: Dec, quantity: Dec, costs: Costs, volume: Dec | null = null, pool: Dec | null = null, limit: Dec | null = null): Execution {
  if (quote <= 0n || quantity <= 0n) throw new OrderError('Price and quantity must be above zero');
  let slip = div(dec(costs.slippage_bps), BPS);
  if (costs.size_impact) slip += impact(mul(quote, quantity), volume, pool);
  if (slip > dec('0.25')) throw new OrderError('This order is too large for the market: it would move the price by more than 25%');
  let price = mul(quote, dec(1) + (side === 'buy' ? slip : -slip));
  if (limit !== null) price = side === 'buy' ? (price < limit ? price : limit) : price > limit ? price : limit;
  const gross = money(mul(price, quantity));
  return { price, quantity, gross, fee: money(div(mul(gross, dec(costs.fee_bps)), BPS)), slippage: money(mul(abs(price - quote), quantity)), slippage_pct: num(mul(div(price, quote) - dec(1), HUNDRED)) };
}
export const shown = (q: Dec) => str(q);

export interface Position {
  asset_id: string;
  symbol: string;
  quantity: Dec;
  cost: Dec;
  opened_at: number | null;
  strategies: Set<string>;
}
export const empty = (asset_id: string, symbol: string): Position => ({ asset_id, symbol, quantity: ZERO, cost: ZERO, opened_at: null, strategies: new Set() });
export function buy(p: Position, quantity: Dec, gross: Dec, fee: Dec, ts: number): Dec {
  if (p.quantity === 0n) p.opened_at = ts;
  p.quantity += quantity;
  p.cost += gross + fee;
  return ZERO;
}
/** Returns the realised profit of this sale. */
export function sell(p: Position, quantity: Dec, gross: Dec, fee: Dec): Dec {
  if (quantity > p.quantity) throw new OrderError(`Only ${shown(p.quantity)} ${p.symbol} available`);
  // Closing the position takes all remaining cost, so no rounding dust is left behind.
  const part = quantity === p.quantity ? p.cost : money(div(mul(p.cost, quantity), p.quantity));
  p.quantity -= quantity;
  p.cost -= part;
  if (p.quantity === 0n) p.opened_at = null;
  return gross - fee - part;
}
/** Every position rebuilt from the fills, which are the source of truth. */
export function positions(fills: Fill[]): Map<string, Position> {
  const book = new Map<string, Position>();
  for (const f of fills) {
    const p = book.get(f.asset_id) ?? empty(f.asset_id, f.symbol);
    book.set(f.asset_id, p);
    const q = dec(f.quantity);
    const gross = money(mul(dec(f.price), q));
    if (f.side === 'buy') {
      buy(p, q, gross, dec(f.fee), f.ts);
      p.strategies.add(f.strategy);
    } else sell(p, q, gross, dec(f.fee));
  }
  return book;
}
/** Realised results by strategy tag. A sale counts for the tag it carries. */
export function byStrategy(fills: Fill[]): Performance['strategies'] {
  const out = new Map<string, Performance['strategies'][number] & { wins: number }>();
  for (const f of fills) {
    const key = f.strategy || 'Untagged';
    const s = out.get(key) ?? { strategy: key, fills: 0, closed: 0, win_rate: null, realized: 0, fees: 0, best: null, worst: null, wins: 0 };
    out.set(key, s);
    s.fills += 1;
    s.fees += Number(f.fee);
    if (f.side === 'sell') {
      const profit = Number(f.realized_pnl);
      s.closed += 1;
      s.wins += profit > 0 ? 1 : 0;
      s.realized += profit;
      s.best = Math.max(s.best ?? profit, profit);
      s.worst = Math.min(s.worst ?? profit, profit);
      s.win_rate = (s.wins / s.closed) * 100;
    }
  }
  return [...out.values()].sort((a, b) => b.realized - a.realized).map(({ wins: _, ...s }) => s);
}
export { units };
