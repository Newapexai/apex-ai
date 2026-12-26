type N = number | null | undefined;
export const NONE = "–";

const compact = new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 });
export const usd = (x: N) => (x == null ? NONE : `$${compact.format(x)}`);
export const count = (x: N) => (x == null ? NONE : compact.format(x));

export function price(x: N) {
  if (x == null) return NONE;
  if (x === 0) return "$0";
  if (Math.abs(x) >= 1) return `$${x.toLocaleString("en", { maximumFractionDigits: 2 })}`;
  const zeros = Math.max(0, Math.floor(-Math.log10(Math.abs(x))));
  return `$${x.toFixed(Math.min(zeros + 4, 14))}`;
}

export const sol = (x: N, digits = 4) => (x == null ? NONE : `${x.toLocaleString("en", { maximumFractionDigits: digits })} SOL`);
export const signed = (x: N, digits = 4) => (x == null ? NONE : `${x > 0 ? "+" : ""}${x.toLocaleString("en", { maximumFractionDigits: digits })} SOL`);
export const amount = (x: N) => (x == null ? NONE : Math.abs(x) >= 100_000 ? compact.format(x) : x.toLocaleString("en", { maximumSignificantDigits: 6 }));
export const pct = (x: N, digits = 1) => (x == null ? NONE : `${x > 0 ? "+" : ""}${x.toFixed(digits)}%`);
export const share = (x: N) => (x == null ? NONE : `${Math.round(x * 100)}%`);
export const short = (a: string) => `${a.slice(0, 4)}…${a.slice(-4)}`;
export const when = (d: string | number | null | undefined) =>
  d == null ? NONE : new Date(typeof d === "number" ? d * 1000 : d).toLocaleString(undefined, { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
export const day = (d: string | null) => (d == null ? NONE : new Date(d).toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" }));

export function age(d: string | null) {
  if (!d) return NONE;
  const m = Math.max(0, (Date.now() - new Date(d).getTime()) / 60_000);
  return m < 60 ? `${Math.floor(m)} min` : m < 2880 ? `${Math.floor(m / 60)} h` : `${Math.floor(m / 1440)} d`;
}
export const ago = (d: string | null | undefined) => (!d ? NONE : Date.now() - new Date(d).getTime() < 60_000 ? "just now" : `${age(d)} ago`);
export const money = (cents: number, currency: string) => new Intl.NumberFormat("en", { style: "currency", currency }).format(cents / 100);
export const scan = (kind: "tx" | "token" | "account", id: string) => `https://solscan.io/${kind}/${id}`;
