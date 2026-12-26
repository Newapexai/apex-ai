/** The analyst: fixed rules that turn a question into facts, calculations and careful readings. Port of backend/apex/ai/analyst.py. */
import type { Asset, Candle, Conversation, Item, Provenance, Quote, Report } from '@/api/types';
import { marketStatus } from './hours';
import { asset, candles, clock, crypto, pegged, quote, sentiment, split, stocks } from './market';
import { Fault, now } from './net';
import * as news from './news';
import * as paper from './paper';
import * as q from './quant';
import rules from './rules.json';
import { latest } from './scanner';
import { read, write } from './store';
import { big, comma, fixed, general, pct, price, signed } from './text';

const DAY = 86400;
const TERMS = rules.terms as unknown as Record<string, [string, string, string]>;
const findTerms = (text: string) => Object.entries(rules.term_patterns).filter(([, p]) => new RegExp(p, 'i').test(text)).map(([k]) => k);
type Reading = { text: string; basis: string[] };
type Answer = [string, Reading[]];

class Evidence {
  items: Item[] = [];
  private add(prefix: string, part: Omit<Item, 'id'>): string {
    const id = prefix + (this.items.filter((i) => i.kind === part.kind).length + 1);
    this.items.push({ id, ...part });
    return id;
  }
  fact(label: string, text: string, from: Provenance | { source: string; as_of: number | null }, subject = ''): string {
    const p = 'fetched_at' in from ? { as_of: from.as_of ?? from.fetched_at, status: from.status as string } : { as_of: from.as_of, status: '' };
    return this.add('F', { kind: 'fact', label, text, source: from.source, subject, ...p });
  }
  calc(label: string, text: string, basis = '', subject = '', as_of: number | null = null): string {
    return this.add('C', { kind: 'calculation', label, text, source: basis, as_of, status: '', subject });
  }
  unknown(label: string, text: string, subject = ''): string {
    return this.add('U', { kind: 'unknown', label, text, source: '', as_of: null, status: '', subject });
  }
  of = (kind: Item['kind']) => this.items.filter((i) => i.kind === kind);
}

/* ---- understanding the question ---- */
async function assetsIn(question: string, context?: string | null): Promise<string[]> {
  const found = new Set(news.findAssets(question));
  for (const w of question.match(/\b[A-Z][A-Z0-9]{1,8}(?:\.[A-Z])?\b/g) ?? []) if (news.TICKERS[w]) found.add(news.TICKERS[w]);
  const lower = question.toLowerCase();
  for (const [coin, [, name]] of Object.entries(rules.crypto as unknown as Record<string, [string, string]>)) if (name.length > 4 && new RegExp(`\\b${news.literal(name.toLowerCase())}\\b`).test(lower)) found.add(`crypto:${coin}`);
  for (const r of (await crypto()).rows) if (r.symbol.length > 2 && new RegExp(`(^|[^\\w$])\\$?${news.literal(r.symbol)}(?!\\w)`).test(question)) found.add(`crypto:${r.id}`);
  return (found.size ? [...found] : context ? [context] : []).slice(0, 4);
}
function intentOf(question: string, assets: string[]): string {
  const text = question.toLowerCase();
  for (const [name, pattern] of rules.intents as [string, string][]) {
    if (!new RegExp(pattern).test(text)) continue;
    if ((name === 'compare' && assets.length < 2) || (['move', 'risk', 'history'].includes(name) && !assets.length)) continue;
    if (name === 'explain' && !findTerms(text).length) continue;
    return name;
  }
  return assets.length >= 2 ? 'compare' : assets.length ? 'asset' : 'market';
}

/* ---- evidence ---- */
interface Data {
  ref: Asset;
  ids: Record<string, string>;
  quote?: Quote;
  snap?: any;
  candles?: Candle[];
}
const coin = (kind: string) => kind === 'crypto' || kind === 'dex';

async function about(ev: Evidence, id: string, brief = false): Promise<Data> {
  const ref = await asset(id);
  const s = ref.symbol;
  const ids: Record<string, string> = {};
  const out: Data = { ref, ids };
  try {
    const x = (out.quote = await quote(id));
    ids.price = ev.fact('price', price(x.price), x.provenance, s);
    if (x.change_pct !== null) ids.change = ev.fact(coin(ref.kind) ? 'change in 24 h' : 'change since previous close', pct(x.change_pct), x.provenance, s);
    if (x.volume_24h && coin(ref.kind) && !brief) ev.fact('24 h volume', big(x.volume_24h), x.provenance, s);
  } catch (e) {
    ev.unknown('price', (e as Error).message, s);
  }
  let h;
  try {
    h = await candles(id, '1d', (await clock()) - 420 * DAY);
  } catch (e) {
    ev.unknown('price history', (e as Error).message, s);
    return out;
  }
  const n = (out.snap = q.flat(q.snapshot(h.candles, ref.kind, '1d')) as any);
  out.candles = h.candles.filter((c) => c.closed);
  const basis = `${n.bars} daily candles from ${h.provenance.source}`;
  const stamp = n.bar_ts ?? null;
  if (n.bars < 2) {
    ev.unknown('indicators', 'not enough price history', s);
    return out;
  }
  const calc = (key: string, label: string, text: (v: number) => string, value: number | null) => {
    if (value === null || value === undefined) ev.unknown(label, 'not enough data to calculate it', s);
    else ids[key] = ev.calc(label, text(value), basis, s, stamp);
  };
  if (n.regime.trend !== 'unknown') ids.regime = ev.calc('market condition', n.regime.label, basis, s, stamp);
  calc('change30', 'change over 30 bars', pct, n.change_30);
  calc('rsi', 'RSI 14', (v) => fixed(v, 1), n.rsi14);
  calc('volatility', 'annualised volatility', (v) => `${fixed(v, 1)}%`, n.volatility);
  calc('drawdown', 'distance below the period high', pct, n.drawdown);
  if (!brief) {
    for (const [key, label] of [['ema20', 'EMA 20'], ['ema50', 'EMA 50'], ['sma200', 'SMA 200']] as const) calc(key, label, price, n[key]);
    calc('macd', 'MACD histogram', (v) => general(v, 4), n.macd_hist);
    calc('atr', 'average daily range (ATR)', (v) => `${fixed(v, 2)}% of price`, n.atr_pct);
    calc('volume', 'latest volume against 20-day average', (v) => `${fixed(v, 2)} times`, n.volume_ratio);
    calc('max_drawdown', 'worst past fall from a peak (not the current loss)', pct, n.max_drawdown);
    for (const side of ['support', 'resistance'] as const) {
      const level = n.levels[side][0];
      if (level) ids[side] = ev.calc(`nearest ${side} estimate`, `${price(level.price)} (${signed(level.distance_pct, 1)}%, ${level.touches} touches)`, basis, s, stamp);
    }
  } else {
    calc('sharpe', 'Sharpe ratio over the period', (v) => fixed(v, 2), n.sharpe);
    calc('max_drawdown', 'worst past fall from a peak (not the current loss)', pct, n.max_drawdown);
  }
  return out;
}
/** Textbook readings of the numbers, each with the evidence it rests on. */
function readings({ snap: n = {}, ids, ref }: Data): Reading[] {
  const s = ref.symbol;
  const out: Reading[] = [];
  const say = (text: string, ...keys: string[]) => void (keys.every((k) => ids[k]) && out.push({ text, basis: keys.map((k) => ids[k]!) }));
  if (n.price && n.ema50 && n.sma200) {
    const above = [n.price > n.ema50, n.price > n.sma200];
    say(above.every(Boolean) ? `${s} trades above its 50- and 200-day averages, which is commonly read as an uptrend.` : !above.some(Boolean) ? `${s} trades below its 50- and 200-day averages, which is commonly read as a downtrend.` : `${s} is between its 50- and 200-day averages, so short- and long-term trends disagree.`, 'ema50', 'sma200');
  } else if (n.price && n.ema50) say(`${s} trades ${n.price > n.ema50 ? 'above' : 'below'} its 50-day average.`, 'ema50');
  if (n.rsi14 != null)
    say(n.rsi14 >= 70 ? 'RSI is above 70. The rise has been fast; that can continue in a strong trend or end in a pullback.' : n.rsi14 <= 30 ? 'RSI is below 30. The fall has been fast; that can end in a rebound or continue in a strong downtrend.' : 'RSI is in its middle range and gives no extreme reading.', 'rsi');
  if ((n.volume_ratio ?? 0) > 1.8) say('Volume is well above normal, so many traders took part in the latest move.', 'volume');
  if (n.regime?.volatility === 'high') say("Daily swings are large compared with this asset's own past year, so any level is easier to overshoot.", 'regime');
  if ((n.drawdown ?? 0) < -40) say('The price is far below its high of the period. Earlier buyers may sell into rises.', 'drawdown');
  return out;
}
async function headlines(ev: Evidence, assets: string[], hours = 72, limit = 6) {
  const list: Awaited<ReturnType<typeof news.recent>> = [];
  for (const a of assets.length ? assets : [undefined]) for (const s of await news.recent(hours, { asset: a, relevance: 'relevant', limit: limit * 5 })) if (!list.some((x) => x.id === s.id)) list.push(s);
  const order = { high: 0, medium: 1, low: 2 };
  const top = list.sort((a, b) => order[a.relevance.level] - order[b.relevance.level]).slice(0, limit);
  for (const s of top) ev.fact('headline', `“${s.title}”${s.also.length ? `, also reported by ${s.also.length} more` : ''}`, { source: s.source, as_of: s.published_at ?? s.fetched_at });
  return top;
}
/** Share of the market that is up over the same period as the change shown for one asset. */
async function breadth(ev: Evidence, kind: 'crypto' | 'stock'): Promise<[number, string] | null> {
  const table = kind === 'crypto' ? await crypto() : await stocks('stocks');
  const moves = (kind === 'crypto' ? (table.rows as Awaited<ReturnType<typeof crypto>>['rows']).filter((r) => (r.volume_24h ?? 0) >= 1e6 && !pegged(r)).map((r) => r.change_24h) : (table.rows as { change_pct: number | null }[]).map((r) => r.change_pct)).filter((m) => m !== null);
  if (moves.length < 20) return null;
  const share = (moves.filter((m) => m > 0).length / moves.length) * 100;
  const p = table.provenance;
  return [share, ev.calc(`share of ${kind === 'crypto' ? 'coins' : 'large US companies'} that rose ${kind === 'crypto' ? 'in the last 24 h' : 'in the latest session'}`, `${fixed(share, 0)}% of ${moves.length}`, `counted in the ${p.source} table`, '', p.as_of ?? p.fetched_at)];
}

/* ---- reports ---- */
function summary({ quote: x, ref, snap }: Data): string {
  if (!x) return `No current price for ${ref.name}.`;
  const move = x.change_pct === null ? '' : `, ${x.change_pct >= 0 ? 'up' : 'down'} ${fixed(Math.abs(x.change_pct), 1)}%`;
  const label = snap?.regime?.label;
  return `${ref.name} ${x.provenance.status === 'saved' ? 'was' : 'is'} at ${price(x.price)}${move}${label && label !== 'unknown' ? `. Condition: ${label}.` : '.'}`;
}
const REPORTS: Record<string, (ev: Evidence, question: string, assets: string[]) => Promise<Answer>> = {
  async asset(ev, _, [id]) {
    const d = await about(ev, id!);
    await headlines(ev, [id!], 72, 4);
    ev.unknown('future price', 'no data source or calculation here can know it');
    return [summary(d), readings(d)];
  },
  async risk(ev, _, [id]) {
    const d = await about(ev, id!);
    const n = d.snap ?? {};
    const out = readings(d);
    if (n.volatility) {
      const day = n.volatility / Math.sqrt(coin(d.ref.kind) ? 365 : 252);
      out.unshift({ text: 'On about one day in three the move is larger than the typical daily move.', basis: [ev.calc('typical daily move', `about ±${fixed(day, 1)}% (one standard deviation)`, 'from the annualised volatility', d.ref.symbol)] });
    }
    if (n.max_drawdown != null) out.splice(1, 0, { text: `In the period examined a buyer at the worst moment was down ${fixed(Math.abs(n.max_drawdown), 0)}%. A larger loss is possible.`, basis: [d.ids.max_drawdown!] });
    ev.unknown('company, protocol and fraud risk', 'not covered by price data', d.ref.symbol);
    return [`Risk profile of ${d.ref.name}`, out];
  },
  async move(ev, _, [id]) {
    const d = await about(ev, id!);
    const out: Reading[] = [];
    const change = d.quote?.change_pct ?? null;
    const market = change === null ? null : await breadth(ev, coin(d.ref.kind) ? 'crypto' : 'stock');
    if (market && change !== null) {
      const same = change > 0 ? market[0] : 100 - market[0];
      out.push({
        text: same > 65 ? 'Most of the market moved the same way, so at least part of the move looks market-wide.' : same < 35 ? 'Most of the market moved the other way, so the move looks specific to this asset.' : 'The market was split, so its general direction does not explain the move.',
        basis: [d.ids.change!, market[1]],
      });
    } else ev.unknown('market breadth', 'no current market table to compare with');
    if ((await headlines(ev, [id!], 48)).length) out.push({ text: 'These stories appeared in the same period. Timing alone does not prove that they caused the move.', basis: ev.of('fact').filter((f) => f.label === 'headline').map((f) => f.id) });
    else ev.unknown('news', 'no matching story in the feeds in the last 48 h', d.ref.symbol);
    if (change !== null && d.snap?.atr_pct) {
      const size = Math.abs(change) / d.snap.atr_pct;
      out.unshift({ text: size < 1 ? "This is within a normal day's range for this asset and may be ordinary noise." : 'This is larger than a normal day for this asset.', basis: [d.ids.change!, ev.calc('move against the average daily range', `${fixed(size, 1)} times`, 'change divided by ATR', d.ref.symbol)] });
    }
    ev.unknown('cause of the move', 'price data shows what happened, not why');
    return [summary(d), [...out, ...readings(d).slice(0, 2)]];
  },
  async compare(ev, _, assets) {
    const rows: Data[] = [];
    for (const a of assets) rows.push(await about(ev, a, true));
    const ok = rows.filter((r) => (r.snap?.bars ?? 0) > 30);
    const out: Reading[] = [];
    const rank = (key: string, id: string, text: string, down: boolean) => {
      const have = ok.filter((r) => r.snap[key] != null).sort((a, b) => (down ? b.snap[key] - a.snap[key] : a.snap[key] - b.snap[key]));
      if (have.length > 1) out.push({ text: `${have[0]!.ref.symbol} ${text}`, basis: have.map((r) => r.ids[id]!) });
    };
    rank('change_30', 'change30', 'had the strongest last 30 bars of the group.', true);
    rank('volatility', 'volatility', 'had the smallest price swings.', false);
    rank('max_drawdown', 'max_drawdown', 'had the smallest worst-case fall.', true);
    rank('sharpe', 'sharpe', 'had the best return for the risk taken in the period.', true);
    ok.forEach((a, i) =>
      ok.slice(i + 1).forEach((b) => {
        const pa = new Map(a.candles!.slice(-180).map((c) => [c.ts, c.close]));
        const pb = new Map(b.candles!.slice(-180).map((c) => [c.ts, c.close]));
        const shared = [...pa.keys()].filter((t) => pb.has(t)).sort((x, y) => x - y);
        const v = q.correlation(shared.map((t) => pa.get(t)!), shared.map((t) => pb.get(t)!));
        const pair = `${a.ref.symbol} and ${b.ref.symbol}`;
        if (v === null) return void ev.unknown('correlation', `too few shared days for ${pair}`);
        const c = ev.calc(`correlation of ${pair}`, `${fixed(v, 2)} over ${shared.length} shared days`, 'daily returns');
        out.push({ text: `${pair} ${v > 0.7 ? 'move closely together, so holding both adds little diversification.' : v > 0.3 ? 'move together to some extent.' : 'have moved largely independently.'}`, basis: [c] });
      }),
    );
    return [`${rows.map((r) => r.ref.symbol).join(' vs ')}: same period, same measures`, out];
  },
  async history(ev, _, [id]) {
    const d = await about(ev, id!);
    const n = d.snap ?? {};
    const s = d.ref.symbol;
    for (const [key, label] of [['change_7', 'change over 7 bars'], ['change_90', 'change over 90 bars'], ['change_365', 'change over one year']] as const) {
      if (n[key] != null) ev.calc(label, pct(n[key]), 'daily closes', s);
      else ev.unknown(label, 'history is too short', s);
    }
    for (const [key, label] of [['sharpe', 'Sharpe ratio, one year'], ['sortino', 'Sortino ratio, one year']] as const) if (n[key] != null) ev.calc(label, fixed(n[key], 2), 'daily returns, no risk-free rate', s);
    return [`Past performance of ${d.ref.name}`, [...readings(d), { text: 'Past performance does not indicate future results.', basis: [] }]];
  },
  async scenario(ev, question, assets) {
    const m = /(\d+(?:\.\d+)?)\s*(?:%|percent)/.exec(question);
    const size = m ? Math.min(Number(m[1]), 99) : 20;
    const shock = /\b(rises?|gains?|up|rall(y|ies)|jumps?|climbs?)\b/i.test(question) ? size : -size;
    const id = assets[0] ?? 'crypto:bitcoin';
    const d = await about(ev, id, true);
    const s = d.ref.symbol;
    const move = `${signed(shock, 0)}%`;
    const out: Reading[] = [];
    if (d.quote) ev.calc('price in the scenario', `${price(d.quote.price * (1 + shock / 100))} after ${move}`, 'hypothetical, applied to the current price', s);
    const c = (d.candles ?? []).map((x) => x.close);
    if (c.length > 120) {
      const r = c.slice(30).map((v, i) => (v / c[i]! - 1) * 100);
      const share = (r.filter((v) => (shock < 0 ? v <= shock : v >= shock)).length / r.length) * 100;
      const [low, mid, high] = [10, 50, 90].map((p) => signed(q.percentile(r, p), 1));
      const basis = [
        ev.calc(`30-day periods with a move of ${move} or more`, `${fixed(share, 1)}% of ${r.length} overlapping periods`, 'daily closes', s),
        ev.calc('range of past 30-day changes', `${low}% (10th percentile), ${mid}% (median), ${high}% (90th)`, 'daily closes', s),
      ];
      out.push({ text: `A move of this size ${share === 0 ? 'has not happened within 30 days in this history, which does not make it impossible' : share < 5 ? 'was rare in this history' : 'has happened repeatedly in this history'}.`, basis });
    }
    const p = await paper.portfolio();
    const held = p.positions.find((x) => x.asset_id === id);
    if (held) {
      const effect = (held.value * shock) / 100;
      out.push({ text: 'Other positions would probably move as well, so the real effect could be larger.', basis: [ev.calc('effect on the paper portfolio', `${effect < 0 ? '' : '+'}${comma(effect, 2)} USD (${signed((effect / p.equity) * 100, 1)}% of equity)`, 'position value, other positions unchanged', s)] });
    }
    ev.unknown('probability of the scenario', 'past frequency is not a forecast');
    return [`Hypothetical: ${d.ref.name} moves ${move}`, out];
  },
  async portfolio(ev) {
    const p = await paper.portfolio();
    const f = paper.performance();
    const base = 'paper-trading ledger';
    const usd = (v: number) => `$${comma(v, 2)}`;
    const eq = ev.calc('simulated equity', usd(p.equity), base);
    ev.calc('cash', usd(p.cash), base);
    const ret = ev.calc('total return', pct(p.total_return_pct), base);
    ev.calc('realised profit', usd(p.realized), base);
    ev.calc('unrealised profit', usd(p.unrealized), base);
    ev.calc('fees paid', usd(p.fees), base);
    ev.calc('maximum drawdown', pct(f.max_drawdown), base);
    if (!p.positions.length) return ['The paper account holds only cash', [{ text: 'There are no open positions to analyse.', basis: [eq] }]];
    const out: Reading[] = [];
    const ids = p.positions.slice(0, 8).map((x) => ev.calc('position', `${usd(x.value)}, ${fixed(x.weight, 1)}% of equity, ${pct(x.unrealized_pct)} against cost`, base, x.symbol));
    const top = p.positions[0]!; // sorted by value
    if (top.weight > 30) out.push({ text: `${top.symbol} alone is ${fixed(top.weight, 0)}% of equity, so the result depends heavily on one asset.`, basis: [ids[0]!] });
    const dex = p.positions.filter((x) => x.asset_id.startsWith('dex:')).reduce((a, x) => a + x.weight, 0);
    if (dex > 5) out.push({ text: `${fixed(dex, 0)}% of equity is in DEX tokens, which can lose nearly all value within hours.`, basis: [eq] });
    if (f.closed_trades < 30) out.push({ text: `With ${f.closed_trades} closed trades the results say little about skill; at least 30 are needed.`, basis: [ret] });
    if (!p.complete) ev.unknown('some current prices', 'positions without a price are valued at their last fill');
    return [`Paper portfolio: ${usd(p.equity)}, ${pct(p.total_return_pct)} since start (simulated)`, out];
  },
  async scanner(ev) {
    const run = latest();
    if (!run) {
      ev.unknown('scanner results', 'the scanner has not run yet');
      return ['No scanner results yet', []];
    }
    const out: Reading[] = [];
    for (const r of run.results.slice(0, 6)) {
      const top = r.factors.filter((f) => f.points > 0).slice(0, 3);
      const id = ev.calc('scanner score', `${fixed(r.score, 0)} of 100, direction ${r.direction}: ${top.map((f) => f.text).join('; ')}`, 'scanner', r.asset.symbol, run.finished_at);
      if (top.length && out.length < 3) out.push({ text: `${r.asset.symbol} stands out mainly for ${top[0]!.label.toLowerCase()}.`, basis: [id] });
    }
    for (const [kind, share] of Object.entries(run.breadth)) ev.calc(`share of ${kind} assets that rose on the last finished day`, `${fixed(share, 0)}%`, 'scanner', '', run.finished_at);
    ev.unknown('what happens next', 'the score measures how unusual an asset is, not where it is going');
    return [`Scanner: ${run.scanned} assets checked`, out];
  },
  async news(ev, _, assets) {
    const stories = await headlines(ev, assets, 72, 8);
    if (!stories.length) {
      ev.unknown('news', 'no matching stories in the last 72 h');
      return ['No matching news', []];
    }
    const facts = ev.of('fact');
    const topics = new Map<string, string[]>();
    stories.forEach((s, i) => {
      const t = s.relevance.reason.split(':')[0]!;
      topics.set(t, [...(topics.get(t) ?? []), facts[i]!.id]);
    });
    ev.unknown('market reaction', 'headlines do not show how much is already in the price');
    return [`${stories.length} stories that matter most from the last three days`, [...topics].map(([t, ids]) => ({ text: `${t}: ${ids.length} ${ids.length === 1 ? 'story' : 'stories'}.`, basis: ids }))];
  },
  async explain(ev, question, assets) {
    const terms = findTerms(question).slice(0, 3);
    const out: Reading[] = terms.map((t) => ({ text: TERMS[t]![2], basis: [ev.fact(TERMS[t]![0], TERMS[t]![1], { source: 'Definition', as_of: null })] }));
    if (assets.length) out.push(...readings(await about(ev, assets[0]!)).slice(0, 3));
    return [TERMS[terms[0]!]![0], out];
  },
  async market(ev) {
    const out: Reading[] = [];
    for (const a of ['crypto:bitcoin', 'crypto:ethereum']) await about(ev, a, true);
    try {
      const { rows, provenance } = await stocks('indices');
      for (const r of rows.slice(0, 4)) ev.fact('level', `${comma(r.price, 2)} (${pct(r.change_pct)})`, provenance, r.name);
    } catch (e) {
      ev.unknown('stock indices', (e as Error).message);
    }
    try {
      const fg = await sentiment();
      const id = ev.fact('crypto fear & greed index', `${fg.value.value} (${fg.value.label})`, fg.provenance);
      if (fg.value.value < 25 || fg.value.value > 75) out.push({ text: `Sentiment is at an extreme (${fg.value.label.toLowerCase()}). Extremes can last for weeks.`, basis: [id] });
    } catch (e) {
      ev.unknown('fear & greed index', (e as Error).message);
    }
    for (const kind of ['crypto', 'stock'] as const) {
      const m = await breadth(ev, kind).catch(() => null);
      if (m) out.push({ text: `The ${kind} market was ${m[0] > 65 ? 'broadly rising' : m[0] < 35 ? 'broadly falling' : 'mixed'} ${kind === 'crypto' ? 'over the last 24 hours' : 'in its latest session'}.`, basis: [m[1]] });
    }
    await headlines(ev, [], 36, 5);
    return ['Market overview', out];
  },
};

export async function report(question: string, context?: string | null): Promise<Report> {
  let assets = await assetsIn(question, context);
  const intent = intentOf(question, assets);
  if (['portfolio', 'scanner', 'market'].includes(intent) || (intent === 'news' && !news.findAssets(question).length)) assets = [];
  const ev = new Evidence();
  const [headline, list] = await REPORTS[intent]!(ev, question, assets);
  const market = marketStatus();
  const kinds = assets.map((a) => split(a)[0]);
  if (kinds.some((k) => k === 'stock' || k === 'etf' || k === 'index') && !market.open) ev.unknown('current trading', `the US market is closed (${market.reason}); prices are from the last session`);
  const at = await clock();
  if (now() - at > 3600) ev.unknown('what happened since', `the data of this answer was saved ${new Date(at * 1000).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}`);
  return { intent, assets: await Promise.all(assets.map(asset)), headline, facts: ev.of('fact'), calculations: ev.of('calculation'), readings: list, unknown: ev.of('unknown'), generated_at: now(), synthetic: false };
}

/* ---- conversations ---- */
type Message = { id: number; ts: number; role: 'user' | 'assistant'; payload: { text?: string; report?: Report; ai?: null } };
type Talk = { id: number; created_at: number; title: string; messages: Message[] };
const talks = () => read<Talk[]>('conversations', []);
export const NO_MODEL = 'the phone edition works with fixed rules only';

export async function ask(question: string, id: number | null | undefined, context: string | null | undefined): Promise<object[]> {
  const text = question.trim();
  const list = talks();
  let talk = list.find((t) => t.id === id);
  if (!talk) list.unshift((talk = { id: Math.max(0, ...list.map((t) => t.id)) + 1, created_at: now(), title: text.slice(0, 80), messages: [] }));
  const next = () => (talk.messages[talk.messages.length - 1]?.id ?? 0) + 1;
  talk.messages.push({ id: next(), ts: now(), role: 'user', payload: { text } });
  const events: object[] = [];
  try {
    const r = await report(text, context);
    const message = next();
    talk.messages.push({ id: message, ts: now(), role: 'assistant', payload: { report: r, ai: null } });
    events.push({ type: 'report', conversation_id: talk.id, message_id: message, report: r }, { type: 'done', ai: null, reason: NO_MODEL });
  } catch (e) {
    if (!(e instanceof Fault)) throw e;
    events.push({ type: 'error', conversation_id: talk.id, message: e.message });
  }
  write('conversations', [talk, ...talks().filter((t) => t.id !== talk.id)].slice(0, 40).map((t) => ({ ...t, messages: t.messages.slice(-40) })));
  return events;
}
export const conversations = (): Conversation[] => talks().sort((a, b) => b.id - a.id).map((t) => ({ ...t, messages: t.messages.length }));
export const conversation = (id: number) => talks().find((t) => t.id === id);
export const removeConversation = (id: number) => void write('conversations', talks().filter((t) => t.id !== id));
