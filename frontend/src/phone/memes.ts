/** Tokens: activity and risk are separate, because being popular never makes a token safer. Same rules as backend/apex/memes/engine.py. */
import type { Evidence, Meme, Memes, Provenance } from '@/api/types';
import { dexPair, prov, screener, split, type Pool } from './market';
import { cached, Fault, get, net, now } from './net';
import rules from './rules.json';
import { round } from './quant';
import { saved, savedMemes } from './saved';
import { comma, fixed, signed } from './text';

type Past = { ts: number; liquidity: number | null };
const FLAGS = rules.flags as unknown as Record<string, [string, number]>;
const CRYPTO = Object.values(rules.crypto) as unknown as [string, string][];
const KNOWN = new Set(CRYPTO.map(([s]) => s));
const NAMES = new Set(CRYPTO.map(([, n]) => n.toLowerCase()));
const usd = (x: number) => `$${comma(x, 0)}`;

export function assess(p: Pool, at: number, past: Past[] = [], holders: Meme['holders'] = null, promoted: string | boolean | null = null): Omit<Meme, 'provenance' | 'found_by' | 'history'> {
  const flags: Evidence[] = [];
  const unknown: string[] = [];
  const flag = (key: string, evidence: string) => flags.push({ key, label: FLAGS[key]![0], points: FLAGS[key]![1], evidence });
  const { buys_24h: buys, sells_24h: sells, liquidity: liq } = p;
  if (buys === null || sells === null) unknown.push('Number of buys and sells');
  else if (buys >= 50 && sells <= Math.max(2, buys * 0.02)) flag('no_sells', `${buys} buys but only ${sells} sells in 24 h. Holders may be unable to sell.`);
  else if (buys + sells >= 100 && (sells < buys * 0.35 || buys < sells * 0.35)) flag('one_sided', `${buys} buys against ${sells} sells in 24 h`);
  if (liq === null) unknown.push('Liquidity');
  else {
    if (liq < 25_000) flag('thin', `${usd(liq)} in the pool (below $25,000). A small sale can move the price a lot.`);
    else if (liq < 100_000) flag('low', `${usd(liq)} in the pool (below $100,000)`);
    if (p.volume_24h !== null && liq > 0) {
      const turnover = p.volume_24h / liq;
      const trades = (buys ?? 0) + (sells ?? 0);
      const balanced = trades > 500 && Math.abs((buys ?? 0) - (sells ?? 0)) < trades * 0.01;
      if (turnover > 50 || (turnover > 15 && balanced)) flag('wash', `24 h volume is ${fixed(turnover, 0)} times the liquidity${balanced ? ' with almost equal buys and sells' : ''}. This pattern is typical of wash trading.`);
    }
    const cap = p.market_cap || p.fdv;
    if (cap && liq / cap < 0.02) flag('overvalued', `Liquidity is ${fixed((liq / cap) * 100, 1)}% of the ${usd(cap)} valuation (below 2%). Most holders could not exit near this price.`);
  }
  const old = past.filter((h) => h.liquidity);
  if (liq !== null && old.length) {
    const peak = old.reduce((a, b) => (b.liquidity! > a.liquidity! ? b : a));
    const fall = (liq / peak.liquidity! - 1) * 100;
    if (fall < -30) flag('liquidity_drop', `Liquidity fell ${fixed(Math.abs(fall), 0)}% in ${fixed(Math.max((at - peak.ts) / 3600, 0.1), 1)} h, from ${usd(peak.liquidity!)} to ${usd(liq)}`);
  }
  const hours = p.created_at === null ? null : (at - p.created_at) / 3600;
  if (hours === null) unknown.push('Pool age');
  else if (hours < 24) flag('new', `Pool created ${fixed(hours, 0)} h ago. There is no track record.`);
  else if (hours < 168) flag('young', `Pool created ${fixed(hours / 24, 0)} days ago`);
  const symbol = p.base_symbol.toUpperCase().replace(/^\$+/, '');
  if (KNOWN.has(symbol) || NAMES.has(p.base_name.toLowerCase().trim())) flag('copycat', `Uses the name of the established coin ${symbol}, but it is a different token at a different address`);
  const moves = [p.change_1h, p.change_24h].filter((m) => m !== null);
  if (!moves.length) unknown.push('Price changes');
  else if (Math.min(...moves) < -60) flag('crash', `Price fell ${fixed(Math.abs(Math.min(...moves)), 0)}% within 24 h`);
  else if ((p.change_1h ?? 0) > 60 || (p.change_24h ?? 0) > 200) flag('spike', `Price rose ${fixed(Math.max(...moves), 0)}% within 24 h. Such moves often reverse.`);
  if (holders?.top10_pct != null) {
    if (holders.top10_pct > 50) flag('concentrated', `The 10 largest wallets hold ${fixed(holders.top10_pct, 0)}% of the supply (above 50%; can include exchanges and pools)`);
  } else unknown.push('Holder concentration');
  if (promoted || p.boosts) flag('promoted', promoted === 'profile' && !p.boosts ? 'Somebody paid for a DexScreener profile for this token' : 'Somebody paid to boost this token on DexScreener. Visibility is bought, not earned.');
  if (p.url?.includes('dexscreener')) {
    if (!p.websites?.length && !p.socials?.length) flag('no_links', 'No website or social account is listed');
  } else unknown.push('Website and social links');
  unknown.push('Contract safety (mint, freeze and tax rules are not checked)');
  flags.sort((a, b) => b.points - a.points);

  const signals = activity(p, at, old);
  const risk = Math.min(100, 25 + flags.reduce((a, f) => a + f.points, 0)); // every token of this kind is speculative, even without a flag
  const missing = unknown.length - 1;
  return {
    pair: p, risk, risk_level: risk >= 75 ? 'extreme' : risk >= 50 ? 'high' : 'elevated', flags, activity: round(Math.min(100, signals.reduce((a, s) => a + s.points, 0)), 1), signals, unknown,
    data_quality: missing <= 1 ? 'good' : missing <= 3 ? 'partial' : 'poor', checks: 8, promoted: !!(promoted || p.boosts), holders,
  };
}
/** What is happening now, without judging whether it is good. */
function activity(p: Pool, at: number, old: Past[]): Evidence[] {
  const out: Evidence[] = [];
  const add = (key: string, label: string, points: number, evidence: string, direction = 'neutral') => out.push({ key, label, points: round(points, 1), evidence, direction });
  const { volume_1h: v1, volume_24h: v24 } = p;
  if (v1 !== null && v24 && v24 > 1000) {
    const pace = v1 / (v24 / 24);
    if (pace > 1.8) add('volume', 'Volume rising', Math.min(30, 10 * pace), `The last hour traded ${fixed(pace, 1)} times the daily average pace`, 'up');
  }
  if (v24 && v24 > 1e6) add('active', 'Heavily traded', Math.min(25, 8 * Math.sqrt(v24 / 1e6)), `$${fixed(v24 / 1e6, 1)}M traded in 24 h`);
  for (const [change, label, limit] of [[p.change_1h, '1 h', 10], [p.change_24h, '24 h', 30]] as const)
    if (change !== null && Math.abs(change) > limit) add(`move_${label.slice(0, -2)}h`, 'Unusual price move', Math.min(25, (Math.abs(change) / limit) * 8), `${signed(change, 0)}% in ${label}`, change > 0 ? 'up' : 'down');
  if (p.change_1h !== null && p.change_6h !== null && p.change_1h * p.change_6h < 0 && Math.min(Math.abs(p.change_1h), Math.abs(p.change_6h)) > 8)
    add('swing', 'Abnormal volatility', 15, `${signed(p.change_6h, 0)}% in 6 h, then ${signed(p.change_1h, 0)}% in the last hour`);
  if (p.created_at && at - p.created_at < 86400) add('listing', 'New listing', 15, `First traded ${fixed((at - p.created_at) / 3600, 0)} h ago`);
  if (old.length && p.liquidity) {
    const change = (p.liquidity / old[0]!.liquidity! - 1) * 100;
    if (Math.abs(change) > 15) add('liquidity', 'Liquidity change', Math.min(20, Math.abs(change) / 3), `Liquidity ${signed(change, 0)}% since first seen`, change > 0 ? 'up' : 'down');
  }
  return out.sort((a, b) => b.points - a.points);
}

/* ---- finding tokens ---- */
interface Found {
  pair: Pool;
  promoted: string | boolean | null;
  found_by: string;
}
async function promotedTokens(): Promise<Found[]> {
  const kinds = new Map<string, string>();
  const networks = new Map<string, string[]>();
  for (const [path, kind] of [['/token-boosts/latest/v1', 'boost'], ['/token-boosts/top/v1', 'boost'], ['/token-profiles/latest/v1', 'profile']] as const)
    for (const r of ((await get('dexscreener', path)) ?? []) as any[])
      if (r.chainId && r.tokenAddress && !kinds.has(r.tokenAddress)) {
        kinds.set(r.tokenAddress, kind);
        networks.set(r.chainId, [...(networks.get(r.chainId) ?? []), r.tokenAddress]);
      }
  const out: Found[] = [];
  for (const [network, list] of [...networks].sort((a, b) => b[1].length - a[1].length).slice(0, 5))
    for (let i = 0; i < Math.min(list.length, 60); i += 30)
      for (const p of ((await get('dexscreener', `/tokens/v1/${network}/${list.slice(i, i + 30).join(',')}`)) as any[]).map(screener)) if (p) out.push({ pair: p, promoted: kinds.get(p.base_address) ?? null, found_by: 'DexScreener promotion' });
  return out;
}
const FROM_GT: Record<string, string> = { eth: 'ethereum', polygon_pos: 'polygon', avax: 'avalanche', 'sui-network': 'sui' };
const num = (x: unknown) => (x === null || x === undefined || x === '' || !Number.isFinite(Number(x)) ? null : Number(x));
async function pools(which: 'trending_pools' | 'new_pools', found_by: string): Promise<Found[]> {
  const d = await get('geckoterminal', `/networks/${which}?include=base_token,quote_token,dex&page=1`);
  const tokens = new Map(((d.included ?? []) as any[]).filter((i) => i.type === 'token').map((i) => [i.id, i.attributes ?? {}]));
  return (d.data as any[]).flatMap((x): Found[] => {
    try {
      const a = x.attributes;
      const gt = String(x.id).split(`_${a.address}`)[0]!;
      const network = FROM_GT[gt] ?? gt;
      const baseId: string = x.relationships.base_token.data.id;
      const base = tokens.get(baseId) ?? {};
      const names = String(a.name || '? / ?').split(' / ');
      const [h1, h24] = [a.transactions?.h1 ?? {}, a.transactions?.h24 ?? {}];
      return [{
        promoted: null, found_by,
        pair: {
          key: `dex:${network}:${a.address}`, network, dex: x.relationships.dex?.data?.id ?? 'unknown', pair_address: a.address, base_address: base.address || baseId.slice(gt.length + 1), base_symbol: String(base.symbol || names[0]).slice(0, 24),
          base_name: String(base.name || names[0]).slice(0, 80), quote_symbol: String(tokens.get(x.relationships.quote_token?.data?.id)?.symbol || names[names.length - 1]!.split(' ')[0]).slice(0, 24), price: num(a.base_token_price_usd),
          liquidity: num(a.reserve_in_usd), fdv: num(a.fdv_usd), market_cap: num(a.market_cap_usd), volume_1h: num(a.volume_usd?.h1), volume_24h: num(a.volume_usd?.h24), change_5m: num(a.price_change_percentage?.m5),
          change_1h: num(a.price_change_percentage?.h1), change_6h: num(a.price_change_percentage?.h6), change_24h: num(a.price_change_percentage?.h24), buys_1h: num(h1.buys), sells_1h: num(h1.sells), buys_24h: num(h24.buys),
          sells_24h: num(h24.sells), created_at: a.pool_created_at ? Date.parse(a.pool_created_at) / 1000 : null, url: `https://www.geckoterminal.com/${gt}/pools/${a.address}`, image: String(base.image_url ?? '').startsWith('https://') ? base.image_url : null,
          websites: [], socials: [], boosts: 0,
        },
      }];
    } catch {
      return [];
    }
  });
}
const FEEDS = { DexScreener: promotedTokens, 'GeckoTerminal trending': () => pools('trending_pools', 'GeckoTerminal trending'), 'GeckoTerminal new pools': () => pools('new_pools', 'GeckoTerminal new pools') };

export async function discover(): Promise<Memes> {
  if (net.live) {
    const merged = new Map<string, { pair: Pool; promoted: Found['promoted']; found_by: string[]; provenance: Provenance }>();
    const sources: Memes['sources'] = [];
    await Promise.all(Object.entries(FEEDS).map(async ([name, load]) => {
      try {
        const k = await cached(`memes:${name}`, 180, load);
        const provenance = prov(name.split(' ')[0]!, k.at, { status: k.stale ? 'stale' : 'live' });
        sources.push({ name, error: null, provenance });
        for (const f of k.value) {
          if (rules.quotes.includes(f.pair.base_symbol.toUpperCase()) || !f.pair.price) continue;
          const seen = merged.get(f.pair.key);
          if (seen) Object.assign(seen, { promoted: seen.promoted || f.promoted, found_by: [...new Set([...seen.found_by, f.found_by])] });
          else merged.set(f.pair.key, { pair: f.pair, promoted: f.promoted, found_by: [f.found_by], provenance });
        }
      } catch (e) {
        sources.push({ name, error: (e as Error).message, provenance: null });
      }
    }));
    if (merged.size) {
      // One token can have many pools; the deepest one stands for it.
      const best = new Map<string, { pair: Pool; promoted: Found['promoted']; found_by: string[]; provenance: Provenance }>();
      for (const i of merged.values()) {
        const token = `${i.pair.network}:${i.pair.base_address}`;
        if (!best.has(token) || (i.pair.liquidity ?? 0) > (best.get(token)!.pair.liquidity ?? 0)) best.set(token, i);
      }
      const tokens = [...best.values()].map((i) => ({ ...assess(i.pair, now(), [], null, i.promoted), found_by: i.found_by, provenance: i.provenance })).sort((a, b) => b.activity - a.activity);
      return { tokens, sources: sources.sort((a, b) => a.name.localeCompare(b.name)) };
    }
  }
  const s = await savedMemes();
  return {
    tokens: s.tokens.map((t) => ({ ...assess({ ...t.pair, image: net.live ? t.pair.image : null }, t.provenance.fetched_at, [], null, t.promoted), found_by: t.found_by, provenance: saved(t.provenance) })).sort((a, b) => b.activity - a.activity),
    sources: s.sources.map((x) => ({ ...x, provenance: x.provenance && saved(x.provenance) })),
  };
}
export async function token(id: string): Promise<Meme> {
  if (split(id)[0] !== 'dex') throw new Fault(404, 'Not a DEX token');
  const { pair, provenance } = await dexPair(id);
  const known = (await discover()).tokens.find((t) => t.pair.base_address === pair.base_address);
  let holders: Meme['holders'] = null;
  if (net.live)
    try {
      const gt = Object.entries(FROM_GT).find(([, v]) => v === pair.network)?.[0] ?? pair.network;
      const k = await cached(`holders:${pair.base_address}`, 3600, async () => (await get('geckoterminal', `/networks/${gt}/tokens/${pair.base_address}/info`)).data.attributes.holders ?? {});
      holders = { holders: num(k.value.count), top10_pct: num(k.value.distribution_percentage?.top_10), as_of: k.value.last_updated ? Date.parse(k.value.last_updated) / 1000 : null };
    } catch {
      /* reported as unknown */
    }
  const at = provenance.status === 'saved' ? provenance.fetched_at : now();
  return { ...assess(pair, at, [], holders, known?.promoted ? 'boost' : null), history: [], provenance };
}
export async function find(q: string): Promise<Meme[]> {
  if (net.live) {
    const k = await cached(`find:${q.toLowerCase().slice(0, 60)}`, 120, async () => (((await get('dexscreener', `/latest/dex/search?q=${encodeURIComponent(q)}`)).pairs ?? []) as any[]).map(screener).filter((p) => p !== null));
    return [...k.value].sort((a, b) => (b.liquidity ?? 0) - (a.liquidity ?? 0)).slice(0, 20).map((p) => ({ ...assess(p, now()), found_by: ['Search'], provenance: prov('DexScreener', k.at) }));
  }
  const text = q.toLowerCase();
  return (await discover()).tokens.filter((t) => `${t.pair.base_symbol} ${t.pair.base_name} ${t.pair.base_address}`.toLowerCase().includes(text)).slice(0, 20);
}
