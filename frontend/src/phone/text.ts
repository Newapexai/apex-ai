/** Numbers in sentences, written the same way as in the PC version. */
export const fixed = (x: number, digits: number): string => x.toFixed(digits);
export const signed = (x: number, digits: number): string => (x < 0 ? '-' : '+') + Math.abs(x).toFixed(digits);
export const comma = (x: number, digits: number): string => x.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits });
/** `digits` significant digits without trailing zeros; very small and very large numbers get an exponent. */
export function general(x: number, digits: number, grouped = false): string {
  if (!x) return '0';
  const power = Number(x.toExponential(digits - 1).split('e')[1]);
  if (power < -4 || power >= digits) {
    const [m, e] = x.toExponential(digits - 1).split('e') as [string, string];
    return `${m.includes('.') ? m.replace(/\.?0+$/, '') : m}e${e[0]}${e.slice(1).padStart(2, '0')}`;
  }
  const n = Number(x.toPrecision(digits));
  return grouped ? n.toLocaleString('en-US', { maximumFractionDigits: 20 }) : n.toFixed(Math.max(0, digits - 1 - power)).replace(/(\.\d*?)0+$/, '$1').replace(/\.$/, '');
}
export function price(v: number | null | undefined): string {
  if (v == null) return 'unknown';
  const a = Math.abs(v);
  if (a >= 10) return `$${comma(v, 2)}`;
  if (a >= 1) return `$${comma(v, 4).replace(/0+$/, '').replace(/\.$/, '')}`;
  return v ? `$${a >= 1e-4 ? general(v, 4) : v.toExponential(3)}` : '$0';
}
export function big(v: number | null | undefined): string {
  if (v == null) return 'unknown';
  for (const [size, unit] of [[1e12, 'T'], [1e9, 'B'], [1e6, 'M'], [1e3, 'K']] as const) if (Math.abs(v) >= size) return `$${fixed(v / size, 2)}${unit}`;
  return `$${fixed(v, 0)}`;
}
export const pct = (v: number | null | undefined): string => (v == null ? 'unknown' : `${signed(v, 2)}%`);
