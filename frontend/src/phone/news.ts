/** News: saved stories, plus feeds and a search that a phone may read directly. Labels follow the rules of backend/apex/news. */
import type { Feed, News, Provenance, Story } from '@/api/types';
import { clock, prov } from './market';
import { cached, Fault, get, net, now } from './net';
import rules from './rules.json';
import { savedNews } from './saved';
import { read } from './store';

const ALIASES = rules.aliases as Record<string, string[]>;
const TOPICS = rules.topics as unknown as Record<string, [string, 'high' | 'medium' | 'low', string[]]>;
const STOP = new Set(rules.stopwords);
const CRYPTO = rules.crypto as unknown as Record<string, [string, string]>;
export const TICKERS: Record<string, string> = {
  ...Object.fromEntries(Object.keys(rules.etfs).map((s) => [s, `etf:${s}`])), ...Object.fromEntries(Object.keys(rules.stocks).map((s) => [s, `stock:${s}`])),
  ...Object.fromEntries(Object.entries(CRYPTO).map(([c, [s]]) => [s, `crypto:${c}`])),
};
export const literal = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const BY_ALIAS = Object.fromEntries(Object.entries(ALIASES).flatMap(([id, names]) => names.map((a) => [a, id])));
// No look-behind: older iPhones would refuse the whole file. The character before a name is part of the match instead.
const ALIAS = new RegExp(`(^|[^\\w-])(${Object.keys(BY_ALIAS).map(literal).sort((a, b) => b.length - a.length).join('|')})(?![\\w-]|\\s*:)`, 'gi');
const TICKER = new RegExp(`\\$([A-Z]{1,8}(?:\\.[A-Z])?)\\b|\\b([A-Z]{2,8})\\b(?=\\s+${rules.market_words}\\b)|\\((?:NASDAQ|NYSE|Nasdaq):\\s*([A-Z.]{1,6})\\)`, 'g');

export function findAssets(text: string): string[] {
  const found = new Set<string>();
  ALIAS.lastIndex = 0;
  for (let m = ALIAS.exec(text); m; m = ALIAS.exec(text)) {
    found.add(BY_ALIAS[m[2]!.toLowerCase()]!);
    ALIAS.lastIndex = m.index + m[1]!.length + m[2]!.length; // the next name may start right after this one
  }
  for (const m of text.matchAll(TICKER)) {
    const id = TICKERS[(m[1] ?? m[2] ?? m[3])!];
    if (id) found.add(id);
  }
  return [...found].slice(0, 8);
}
const has = (text: string, word: string) => new RegExp(`(^|[^\\w-])${literal(word)}(?![\\w-])`).test(text);
/** Topics found, and a relevance label with the rule that produced it. */
export function classify(title: string, summary: string, assets: string[]): { topics: string[]; relevance: Story['relevance'] } {
  const text = `${title}. ${summary}`.toLowerCase();
  const rank = { high: 0, medium: 1, low: 2 };
  const hits = Object.entries(TOPICS).flatMap(([key, [label, level, words]]) => {
    const word = words.find((w) => has(text, w));
    return word ? [{ key, label, level, word, inTitle: title.toLowerCase().includes(word) }] : [];
  });
  if (!hits.length) return { topics: [], relevance: { level: 'low', reason: 'No market-moving topic found' } };
  hits.sort((a, b) => rank[a.level] - rank[b.level] || Number(b.inTitle) - Number(a.inTitle));
  const top = hits[0]!;
  const level = top.level === 'high' && !top.inTitle && !assets.length ? 'medium' : top.level;
  return { topics: hits.map((h) => h.key), relevance: { level, reason: `${top.label}: mentions “${top.word}”` } };
}
export function titleWords(title: string): Set<string> {
  const strip = (w: string) => w.replace(/^\.+|\.+$/g, '');
  return new Set((title.toLowerCase().match(/[a-z0-9$%.]+/g) ?? []).filter((w) => !STOP.has(w) && w.length > 1).map((w) => strip(w).replace(/(ing|ed|es|s)$/, '') || w));
}
/** The same story: most words of the shorter headline appear in the other one. */
export function similar(a: Set<string>, b: Set<string>): boolean {
  const shared = [...a].filter((w) => b.has(w)).length;
  const small = Math.min(a.size, b.size);
  const all = a.size + b.size - shared;
  if (small < 4) return shared === a.size && a.size === b.size && a.size > 0;
  return shared / small >= 0.75 && shared / all >= 0.5;
}
/** GDELT puts spaces around every mark: "$10 , 000 In 2026 . It ( BTC ) Won" is "$10,000 In 2026. It (BTC) Won". */
export const rejoin = (t: string) => t.replace(/(\d) ([.,:]) (\d)/g, '$1$2$3').replace(/\s+([.,;:!?%)\]])/g, '$1').replace(/([([$])\s+/g, '$1');

function plain(html: string | null | undefined, limit = 0): string {
  // A parsed document of this kind never runs scripts and never loads anything.
  const strip = (x: string) => new DOMParser().parseFromString(x.replace(/<(script|style|iframe)\b[\s\S]*?(<\/\1\s*>|$)/gi, ' '), 'text/html').body.textContent ?? '';
  let text = strip(html ?? '');
  if (/<[a-z/]/i.test(text)) text = strip(text);
  // eslint-disable-next-line no-control-regex
  text = text.replace(/[\u0000-\u001f\u007f\u200b-\u200f\u202a-\u202e\u2066-\u2069]/g, ' ').replace(/\s+/g, ' ').trim();
  if (!limit || text.length <= limit) return text;
  const cut = text.slice(0, limit);
  const stop = Math.max(cut.lastIndexOf('. '), cut.lastIndexOf('? '), cut.lastIndexOf('! '));
  return stop > limit * 0.4 ? cut.slice(0, stop + 1) : `${cut.slice(0, cut.lastIndexOf(' '))}…`;
}
function link(url: string | null | undefined): string | null {
  try {
    const u = new URL((url ?? '').trim());
    if (!/^https?:$/.test(u.protocol) || u.username) return null;
    for (const k of [...u.searchParams.keys()]) if (/^(utm_|fbclid|gclid|cmpid|ref$|src$|guccounter|mod$)/i.test(k)) u.searchParams.delete(k);
    u.protocol = 'https:';
    u.hash = '';
    return u.toString();
  } catch {
    return null;
  }
}

const LIVE = { 'WSJ Markets': '/RSSMarketsMain', MarketWatch: '/mw_topstories' } as Record<string, string>;
async function feed(name: string): Promise<Story[]> {
  const doc = new DOMParser().parseFromString(await get('wsj', LIVE[name]!, 'text'), 'text/xml');
  const items = [...doc.getElementsByTagName('item')].slice(0, 60);
  if (!items.length) throw new Fault(503, `${name}: no stories in the feed`);
  return items.flatMap((e): Story[] => {
    const text = (tag: string) => e.getElementsByTagName(tag)[0]?.textContent;
    const url = link(text('link'));
    const title = plain(text('title'), 220);
    if (!url || !title) return [];
    const stamp = Date.parse(text('pubDate') ?? '') / 1000;
    const summary = plain(text('description'), 320);
    const assets = findAssets(`${title}. ${summary}`);
    return [{ id: url, url, title, summary: summary === title ? '' : summary, source: name, category: 'stocks', published_at: Number.isFinite(stamp) && stamp < now() + 3600 ? stamp : null, fetched_at: now(), assets, ...classify(title, summary, assets), also: [] }];
  });
}
const enabled = (name: string) => !read<string[]>('feeds-off', []).includes(name);
let state: { stories: Story[]; at: number } | null = null;

async function all(): Promise<{ stories: Story[]; refreshed_at: number | null }> {
  const s = await savedNews();
  const fresh: Story[] = [];
  let at = s.refreshed_at;
  if (net.live)
    for (const name of Object.keys(LIVE)) {
      if (!enabled(name)) continue;
      try {
        const k = await cached(`feed:${name}`, 600, () => feed(name));
        fresh.push(...k.value);
        at = Math.max(at ?? 0, k.at);
      } catch {
        /* its state is shown in Settings */
      }
    }
  if (!fresh.length) return s;
  if (state?.at !== at) {
    const words = s.stories.map((x) => titleWords(x.title));
    const known = new Set(s.stories.map((x) => link(x.url)));
    const add = fresh.filter((f) => !known.has(f.url) && !words.some((w) => similar(titleWords(f.title), w)));
    state = { at: at ?? 0, stories: [...add, ...s.stories].sort((a, b) => (b.published_at ?? b.fetched_at) - (a.published_at ?? a.fetched_at)) };
  }
  return { stories: state.stories, refreshed_at: at };
}
export async function list(f: { category?: string; asset?: string; topic?: string; q?: string; relevance?: string; since?: number; limit?: number }): Promise<News> {
  const { stories, refreshed_at } = await all();
  const words = (f.q ?? '').toLowerCase().split(/\s+/).filter(Boolean).slice(0, 6);
  const fits = (s: Story) =>
    enabled(s.source) && (!f.category || s.category === f.category) && (!f.asset || s.assets.includes(f.asset)) && (!f.topic || s.topics.includes(f.topic)) &&
    (!f.relevance || (f.relevance === 'relevant' ? s.relevance.level !== 'low' || s.assets.length > 0 : s.relevance.level === f.relevance)) &&
    (!f.since || (s.published_at ?? s.fetched_at) > f.since) && words.every((w) => `${s.title} ${s.summary}`.toLowerCase().includes(w));
  return { stories: stories.filter(fits).slice(0, f.limit ?? 60), refreshed_at };
}
/** The last days before "now", which is the moment of saving when there is no live data. */
export const recent = async (hours: number, f: Parameters<typeof list>[0]) => (await list({ ...f, since: (await clock()) - hours * 3600 })).stories;

export async function web(q: string): Promise<{ stories: Partial<Story>[]; provenance: Provenance | null; error?: string }> {
  const words = (q.match(/[\w&.-]+/g) ?? []).join(' ').slice(0, 80);
  if (words.length < 3) return { stories: [], provenance: null };
  if (!net.live) return { stories: [], provenance: null, error: 'The search across world news needs a live connection' };
  try {
    const k = await cached(`gdelt:${words.toLowerCase()}`, 1800, async () => {
      const d = await get('gdelt', `/api/v2/doc/doc?${new URLSearchParams({ query: `${words} sourcelang:english`, mode: 'ArtList', format: 'json', maxrecords: '40', timespan: '3d', sort: 'DateDesc' })}`);
      return ((d.articles ?? []) as any[]).flatMap((a) => {
        const url = link(a.url);
        const title = rejoin(plain(a.title, 220));
        const s = String(a.seendate ?? '');
        return url && title ? [{ id: url, url, title, source: String(a.domain ?? ''), published_at: Date.parse(`${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6, 8)}T${s.slice(9, 11)}:${s.slice(11, 13)}:${s.slice(13, 15)}Z`) / 1000 || null }] : [];
      });
    });
    const kept: { words: Set<string>; story: (typeof k.value)[number] }[] = [];
    for (const story of k.value) {
      const w = titleWords(story.title);
      if (!kept.some((x) => similar(w, x.words))) kept.push({ words: w, story });
    }
    return { stories: kept.map((x) => x.story), provenance: prov('GDELT', k.at, { status: k.stale ? 'stale' : 'live' }) };
  } catch (e) {
    return { stories: [], provenance: null, error: (e as Error).message };
  }
}
export async function feeds(): Promise<Feed[]> {
  const s = await savedNews();
  const names = [...new Map(rules.feeds.map((f) => [f.name, f])).values()].filter((f) => LIVE[f.name] || s.stories.some((x) => x.source === f.name));
  return names.map((f) => ({ name: f.name, url: f.url, category: f.category, enabled: enabled(f.name), custom: false, state: 'ok', last_success: s.refreshed_at, stories: s.stories.filter((x) => x.source === f.name).length, error: null }));
}
