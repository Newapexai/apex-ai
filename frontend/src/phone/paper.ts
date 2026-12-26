/** The simulated account on this phone. Nothing here can reach a real market. Same rules as backend/apex/paper/service.py. */
import type { Fill, OrderInput, PaperConfig, PaperOrder, Performance, Portfolio, Position as Row, Preview, Quote } from '@/api/types';
import { dec, div, mul, num, str, units, ZERO, type Dec } from './decimal';
import { marketStatus } from './hours';
import { buy, byStrategy, empty, execute, OrderError, positions, sell, shown, type Costs, type Execution } from './ledger';
import { asset, dexPair, quote, settled, split } from './market';
import { net, now } from './net';
import * as q from './quant';
import { read, write } from './store';
import { comma } from './text';

type Order = PaperOrder & { reserved: string };
type FullFill = Fill & { quote_price: string; order_id: number; quote_as_of: number };
interface Account {
  opened_at: number;
  starting_cash: string;
  cash: string;
  next: number;
  orders: Order[];
  fills: FullFill[];
  equity: [number, number][];
}
const CONFIG: PaperConfig = { starting_cash: 100_000, fee_crypto_bps: 10, fee_dex_bps: 30, fee_stock_bps: 1, slippage_bps: 5, size_impact: true };
export const config = (): PaperConfig => ({ ...CONFIG, ...read<Partial<PaperConfig>>('paper-config', {}) });
export function saveConfig(c: PaperConfig): PaperConfig {
  const limits = { starting_cash: [100, 1e9], fee_crypto_bps: [0, 500], fee_dex_bps: [0, 1000], fee_stock_bps: [0, 500], slippage_bps: [0, 500] } as const;
  for (const [k, [low, high]] of Object.entries(limits)) {
    const v = c[k as keyof typeof limits];
    if (!(v >= low && v <= high)) throw new OrderError(`${k.replace(/_/g, ' ').replace('bps', '(basis points)')} must be between ${low} and ${high}`);
  }
  return write('paper-config', { ...CONFIG, ...c });
}
const fresh = (cash: number): Account => ({ opened_at: now(), starting_cash: String(cash), cash: String(cash), next: 1, orders: [], fills: [], equity: [[now(), cash]] });
let account: Account = read<Account | null>('paper', null) ?? write('paper', fresh(config().starting_cash));
const keep = () => write('paper', account);
export const reload = () => void (account = read<Account | null>('paper', null) ?? write('paper', fresh(config().starting_cash)));

export function reset(cash?: number): void {
  if (cash !== undefined) saveConfig({ ...config(), starting_cash: cash });
  account = fresh(config().starting_cash);
  keep();
}
const openOrders = () => account.orders.filter((o) => o.status === 'open');

/** Cash and quantities that waiting orders have not reserved already. */
function available(without?: number): { cash: Dec; held: Map<string, Dec> } {
  let cash = dec(account.cash);
  const held = new Map([...positions(account.fills)].map(([k, p]) => [k, p.quantity]));
  for (const o of openOrders()) {
    if (o.id === without) continue;
    if (o.side === 'buy') cash -= dec(o.reserved);
    else held.set(o.asset_id, (held.get(o.asset_id) ?? ZERO) - dec(o.quantity));
  }
  return { cash, held };
}
function positive(text: string | undefined, what: string): Dec {
  let v: Dec;
  try {
    v = dec((text ?? '').replace(/,/g, ''));
  } catch {
    throw new OrderError(`${what} is not a number`);
  }
  if (v <= 0n) throw new OrderError(`${what} must be above zero`);
  if (v > dec('1e18')) throw new OrderError(`${what} is too large`);
  return v;
}
const costs = (kind: string): Costs => {
  const c = config();
  return { fee_bps: kind === 'crypto' ? c.fee_crypto_bps : kind === 'dex' ? c.fee_dex_bps : c.fee_stock_bps, slippage_bps: c.slippage_bps, size_impact: c.size_impact };
};
const isStock = (kind: string) => kind === 'stock' || kind === 'etf';

/** A quote that may be traded on. With saved data only, the saved price counts for everything and the app says so on every page. */
async function price(id: string): Promise<{ quote: Quote; pool: Dec | null }> {
  const [kind] = split(id);
  if (kind === 'index') throw new OrderError('An index cannot be traded. Use an ETF such as SPY or QQQ.');
  const found = await quote(id).catch((e: Error) => {
    throw new OrderError(`No current price: ${e.message}`);
  });
  const p = found.provenance;
  if (net.live && (p.status === 'stale' || p.status === 'saved') && !(isStock(kind) && settled(p)))
    throw new OrderError(`The newest price of ${found.symbol} here is from ${new Date((p.as_of ?? p.fetched_at) * 1000).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}. Orders need a current price.`);
  let pool: Dec | null = null;
  if (kind === 'dex') {
    const { pair } = await dexPair(id);
    if (!pair.liquidity) throw new OrderError('The liquidity of this pool is unknown, so a realistic fill cannot be simulated');
    pool = dec(pair.liquidity);
  }
  return { quote: found, pool };
}
const closed = (kind: string) => net.live && isStock(kind) && !marketStatus().open;

function fillPrice(side: 'buy' | 'sell', x: Quote, quantity: Dec, pool: Dec | null, limit: Dec | null, at = x.price): Execution {
  const dollars = x.volume_24h === null ? null : dec(x.volume_24h * (x.kind === 'crypto' || x.kind === 'dex' ? 1 : x.price));
  return execute(side, dec(at), quantity, costs(x.kind), dollars, pool, limit);
}
function size(o: OrderInput, x: Quote, pool: Dec | null, limit: Dec | null): Dec {
  if (!o.quantity === !o.amount) throw new OrderError('Give either a quantity or an amount');
  let quantity: Dec;
  if (o.quantity) quantity = units(positive(o.quantity, 'Quantity'));
  else {
    const amount = positive(o.amount, 'Amount');
    const guess = fillPrice(o.side, x, div(amount, limit ?? dec(x.price)), pool, null).price;
    const unit = limit === null ? guess : o.side === 'buy' && guess < limit ? guess : limit;
    // An amount to buy includes the fee, so "spend 1,000" never costs more than 1,000.
    quantity = units(o.side === 'buy' ? div(amount, mul(unit, dec(1) + div(dec(costs(x.kind).fee_bps), dec(10_000)))) : div(amount, unit));
  }
  if (quantity <= 0n) throw new OrderError('The order is too small');
  return quantity;
}
const dollars = (d: Dec) => comma(num(d), 2);
const short = (side: string, needs: Dec, has: Dec) => (side === 'buy' ? `Needs ${dollars(needs)} USD, but only ${dollars(has)} USD is available` : '');

async function terms(o: OrderInput) {
  const { quote: x, pool } = await price(o.asset_id);
  const limit = o.type === 'limit' ? positive(o.limit_price, 'Limit price') : null;
  return { x, pool, limit, quantity: size(o, x, pool, limit) };
}
export async function preview(o: OrderInput): Promise<Preview> {
  const { x, pool, limit, quantity } = await terms(o);
  const waits = limit !== null && (o.side === 'buy' ? dec(x.price) > limit : dec(x.price) < limit);
  const ex = fillPrice(o.side, x, quantity, pool, limit, waits ? num(limit) : x.price);
  const { cash, held } = available();
  const total = o.side === 'buy' ? ex.gross + ex.fee : ex.gross - ex.fee;
  const has = held.get(o.asset_id) ?? ZERO;
  const shut = closed(x.kind);
  return {
    symbol: x.symbol, quantity: str(quantity), quote: x.price, price: num(ex.price), gross: num(ex.gross), fee: num(ex.fee), slippage_cost: num(ex.slippage), slippage_pct: ex.slippage_pct, total: num(total),
    cash_after: num(o.side === 'buy' ? cash - total : cash + total), problem: o.side === 'buy' ? (total > cash ? short('buy', total, cash) : '') : quantity > has ? `Only ${shown(has)} ${x.symbol} is available to sell` : '',
    waits_for: shut ? 'market open' : waits ? 'limit price' : null, next_open: shut ? marketStatus().next_open : null, provenance: x.provenance,
  };
}
let queue: Promise<unknown> = Promise.resolve();
/** One change of the account at a time. */
function alone<T>(work: () => Promise<T> | T): Promise<T> {
  const next = queue.then(work, work);
  queue = next.catch(() => undefined);
  return next;
}
export async function place(o: OrderInput): Promise<PaperOrder> {
  const { x, pool, limit, quantity } = await terms(o);
  const shut = closed(x.kind);
  const order = await alone(() => {
    const { cash, held } = available();
    let reserve = ZERO;
    if (o.side === 'sell') {
      const has = held.get(o.asset_id) ?? ZERO;
      if (quantity > has) throw new OrderError(`Only ${shown(has)} ${x.symbol} is available to sell`);
    } else {
      const ex = fillPrice('buy', x, quantity, pool, limit, limit === null ? x.price : num(limit));
      reserve = ex.gross + ex.fee;
      if (shut && limit === null) reserve = mul(reserve, dec('1.05'));
      if (reserve > cash) throw new OrderError(short('buy', reserve, cash));
    }
    const made: Order = {
      id: account.next++, asset_id: o.asset_id, symbol: x.symbol, side: o.side, type: o.type, quantity: str(quantity), limit_price: limit === null ? null : str(limit), status: 'open', strategy: (o.strategy ?? '').trim().slice(0, 60),
      note: (o.note ?? '').trim().slice(0, 300), reserved: str(reserve), created_at: now(), closed_at: null,
    };
    account.orders.unshift(made);
    if (!shut && touched(made, x, true)) fill(made, x, pool);
    keep();
    return made;
  });
  await record();
  return order;
}
function touched(o: Order, x: Quote, first = false): boolean {
  if (o.type === 'market') return true;
  if (!first && (x.provenance.as_of ?? x.provenance.fetched_at) < o.created_at) return false; // a price from before the order cannot fill it
  const p = dec(x.price);
  const limit = dec(o.limit_price!);
  return o.side === 'buy' ? p <= limit : p >= limit;
}
/** Fills the order, or refuses it when the account no longer covers it. */
function fill(o: Order, x: Quote, pool: Dec | null): boolean {
  const quantity = dec(o.quantity);
  try {
    const ex = fillPrice(o.side, x, quantity, pool, o.limit_price ? dec(o.limit_price) : null);
    const effect = o.side === 'buy' ? -(ex.gross + ex.fee) : ex.gross - ex.fee;
    if (o.side === 'buy' && available(o.id).cash + effect < 0n) throw new OrderError('Not enough virtual cash at the fill price');
    const p = positions(account.fills).get(o.asset_id) ?? empty(o.asset_id, o.symbol);
    const realized = (o.side === 'buy' ? buy : sell)(p, quantity, ex.gross, ex.fee, now());
    account.fills.push({
      id: account.fills.length + 1, order_id: o.id, asset_id: o.asset_id, symbol: o.symbol, side: o.side, quantity: o.quantity, quote_price: String(x.price), price: str(ex.price), fee: str(ex.fee), slippage_cost: str(ex.slippage),
      realized_pnl: str(realized), strategy: o.strategy, quote_source: x.provenance.source + (x.provenance.status === 'saved' ? ' (saved price)' : ''), quote_as_of: x.provenance.as_of ?? x.provenance.fetched_at, ts: now(),
    });
    account.cash = str(dec(account.cash) + effect);
    Object.assign(o, { status: 'filled', closed_at: now() });
    return true;
  } catch (e) {
    Object.assign(o, { status: 'rejected', closed_at: now(), note: (e as Error).message });
    return false;
  }
}
export const cancel = (id: number) =>
  alone(() => {
    const o = openOrders().find((x) => x.id === id);
    if (!o) return false;
    Object.assign(o, { status: 'cancelled', closed_at: now() });
    keep();
    return true;
  });
/** Tries waiting orders at the newest prices. Returns what happened, for the messages on screen. */
export async function match(): Promise<{ kind: 'fill' | 'reject'; symbol: string; reason: string }[]> {
  const out: { kind: 'fill' | 'reject'; symbol: string; reason: string }[] = [];
  for (const o of openOrders().reverse()) {
    const [kind] = split(o.asset_id);
    if (closed(kind)) continue;
    const p = await price(o.asset_id).catch(() => null);
    if (!p) continue;
    await alone(() => {
      if (o.status !== 'open' || !touched(o, p.quote)) return;
      if (isStock(kind) && (p.quote.provenance.as_of ?? p.quote.provenance.fetched_at) < o.created_at) return; // wait for a trade after the order
      const ok = fill(o, p.quote, p.pool);
      keep();
      out.push({ kind: ok ? 'fill' : 'reject', symbol: o.symbol, reason: o.note });
    });
  }
  if (out.length) await record();
  return out;
}

export async function portfolio(): Promise<Portfolio> {
  const rows: Row[] = [];
  let value = ZERO;
  let cost = ZERO;
  let complete = true;
  for (const [id, p] of positions(account.fills)) {
    if (p.quantity <= 0n) continue;
    const x = await quote(id).catch(() => null);
    if (!x) complete = false;
    const at = x ? dec(x.price) : dec(account.fills.filter((f) => f.asset_id === id).pop()!.price);
    const worth = mul(p.quantity, at);
    value += worth;
    cost += p.cost;
    rows.push({
      asset_id: id, symbol: p.symbol, quantity: str(p.quantity), average_cost: num(div(p.cost, p.quantity)), price: num(at), value: num(worth), cost: num(p.cost), unrealized: num(worth - p.cost),
      unrealized_pct: p.cost ? (num(worth) / num(p.cost) - 1) * 100 : null, change_24h: x?.change_pct ?? null, weight: 0, strategies: [...p.strategies].filter(Boolean).sort(), provenance: x?.provenance ?? null,
    });
  }
  const cash = dec(account.cash);
  const start = dec(account.starting_cash);
  const equity = num(cash + value);
  const midnight = new Date().setUTCHours(0, 0, 0, 0) / 1000;
  const base = account.equity.filter(([t]) => t < midnight).pop()?.[1] ?? num(start);
  for (const r of rows) r.weight = equity ? (r.value / equity) * 100 : 0;
  return {
    opened_at: account.opened_at, starting_cash: num(start), cash: num(cash), available_cash: num(available().cash), positions_value: num(value), equity, realized: num(account.fills.reduce((a, f) => a + dec(f.realized_pnl), ZERO)),
    unrealized: num(value - cost), fees: num(account.fills.reduce((a, f) => a + dec(f.fee), ZERO)), total_return: equity - num(start), total_return_pct: (equity / num(start) - 1) * 100, day_change: equity - base,
    day_change_pct: base ? (equity / base - 1) * 100 : null, complete, positions: rows.sort((a, b) => b.value - a.value), open_orders: openOrders(),
  };
}
/** One point of the equity curve. A long history is thinned out, so it always fits into the phone's storage. */
export async function record(): Promise<void> {
  const { equity } = await portfolio();
  account.equity.push([now(), q.round(equity, 2)]);
  if (account.equity.length > 3000) account.equity = account.equity.filter((_, i, all) => i % 2 === 0 || i > all.length - 500);
  keep();
}
export const lastRecord = () => account.equity[account.equity.length - 1]?.[0] ?? 0;
export function performance(): Performance {
  const values = account.equity.map(([, v]) => v);
  const dd = q.drawdowns(values);
  const daily = [...new Map(account.equity.map(([t, v]) => [Math.floor(t / 86400), v])).values()];
  const done = account.fills.filter((f) => f.side === 'sell').map((f) => Number(f.realized_pnl));
  const won = done.filter((x) => x > 0);
  const lost = -done.filter((x) => x < 0).reduce((a, b) => a + b, 0);
  return {
    equity: account.equity.map(([ts, equity], i) => ({ ts, equity, drawdown: dd[i]! })), max_drawdown: q.maxDrawdown(values)?.pct ?? 0, sharpe: q.sharpe(q.returns(daily), 365), days: daily.length, closed_trades: done.length,
    win_rate: done.length ? (won.length / done.length) * 100 : null, profit_factor: lost ? won.reduce((a, b) => a + b, 0) / lost : null, strategies: byStrategy(account.fills),
  };
}
export const past = () => ({ orders: account.orders.slice(0, 200), fills: [...account.fills].reverse().slice(0, 200) });
export { asset };
