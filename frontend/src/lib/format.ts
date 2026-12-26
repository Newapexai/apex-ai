export const NONE = '–';
type N = number | null | undefined;
const ok = (v: N): v is number => typeof v === 'number' && Number.isFinite(v);
const sub = '₀₁₂₃₄₅₆₇₈₉';

/** Prices keep the digits that matter: cents for large ones, four significant digits for small ones. */
export function price(v: N, sign = '$'): string {
  if (!ok(v)) return NONE;
  const a = Math.abs(v);
  const minus = v < 0 ? '−' : '';
  if (a === 0) return `${sign}0`;
  if (a >= 1000) return `${minus}${sign}${a.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  if (a >= 1) return `${minus}${sign}${a.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: a < 10 ? 4 : 2 })}`;
  if (a >= 0.0001) return `${minus}${sign}${a.toPrecision(4)}`;
  // 0.00000001234 is written 0.0₇1234, the usual notation for tokens with many zeros
  const [digits, exponent] = a.toExponential(3).split('e');
  const zeros = -Number(exponent) - 1;
  return `${minus}${sign}0.0${[...String(zeros)].map((d) => sub[Number(d)]).join('')}${digits.replace('.', '')}`;
}

export function big(v: N, sign = '$'): string {
  if (!ok(v)) return NONE;
  const a = Math.abs(v);
  for (const [size, unit] of [
    [1e12, 'T'],
    [1e9, 'B'],
    [1e6, 'M'],
    [1e3, 'K'],
  ] as const)
    if (a >= size) return `${v < 0 ? '−' : ''}${sign}${(a / size).toFixed(a / size >= 100 ? 0 : a / size >= 10 ? 1 : 2)}${unit}`;
  return `${v < 0 ? '−' : ''}${sign}${a.toFixed(a >= 10 || a === 0 ? 0 : 2)}`;
}

export function money(v: N, signed = false): string {
  if (!ok(v)) return NONE;
  const text = Math.abs(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const zero = Math.abs(v) < 0.005;
  return `${zero ? '' : v < 0 ? '−' : signed ? '+' : ''}$${text}`;
}

export function pct(v: N, signed = true, digits = 2): string {
  if (!ok(v)) return NONE;
  const text = Math.abs(v).toFixed(Math.abs(v) >= 1000 ? 0 : digits);
  return `${Number(text) === 0 ? '' : v < 0 ? '−' : signed ? '+' : ''}${text}%`;
}

export function num(v: N, digits = 2): string {
  if (!ok(v)) return NONE;
  return `${v < 0 ? '−' : ''}${Math.abs(v).toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
}

/** Quantities arrive as decimal strings. They are shortened for display only. */
export function quantity(v: string | number | null | undefined): string {
  if (v === null || v === undefined) return NONE;
  const n = Number(v);
  if (!Number.isFinite(n)) return String(v);
  if (Math.abs(n) >= 1e6) return big(n, '');
  return n.toLocaleString('en-US', { maximumFractionDigits: Math.abs(n) >= 1000 ? 2 : 8 });
}

const day = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short' });
const dayYear = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
const clock = new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit' });
export const time = (ts: N) => (ok(ts) ? clock.format(ts * 1000) : NONE);
export const date = (ts: N) => (ok(ts) ? dayYear.format(ts * 1000) : NONE);
export function dateTime(ts: N): string {
  if (!ok(ts)) return NONE;
  const d = new Date(ts * 1000);
  return `${(d.getFullYear() === new Date().getFullYear() ? day : dayYear).format(d)}, ${clock.format(d)}`;
}
/** Daily bars are dated in UTC. Local time could show the day before. */
export const utcDate = (ts: N) => (ok(ts) ? new Date(ts * 1000).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }) : NONE);

export function span(seconds: number): string {
  const s = Math.max(0, seconds);
  if (s < 60) return `${Math.floor(s)} s`;
  if (s < 3600) return `${Math.floor(s / 60)} min`;
  if (s < 36 * 3600) return `${Math.floor(s / 3600)} h`;
  return `${Math.floor(s / 86400)} d`;
}
export const ago = (ts: N, now = Date.now() / 1000) => (!ok(ts) ? 'never' : now - ts < 5 ? 'just now' : `${span(now - ts)} ago`);
export const until = (ts: N, now = Date.now() / 1000) => (!ok(ts) ? NONE : ts <= now ? 'now' : `in ${span(ts - now)}`);
export const direction = (v: N): 'up' | 'down' | 'flat' => (!ok(v) || Math.abs(v) < 0.005 ? 'flat' : v > 0 ? 'up' : 'down');
export const plural = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`;

/** Holidays keep their capital letter, ordinary reasons read as part of the sentence. */
export const closedWhy = (reason: string): string => (/^(Weekend|Outside)/.test(reason) ? reason.toLowerCase() : reason);

/** A readable name from an asset id: "crypto:shiba-inu" is Shiba Inu, "stock:NVDA" is NVDA. */
export const idName = (id: string): string => {
  const [kind, rest = id] = id.split(/:(.*)/);
  return kind === 'crypto' ? rest.replace(/(^|-)([a-z])/g, (_, dash: string, c: string) => (dash ? ' ' : '') + c.toUpperCase()) : rest;
};
