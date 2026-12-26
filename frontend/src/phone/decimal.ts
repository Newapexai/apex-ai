/** Exact decimals with 24 places on BigInt, so that the simulated account never collects rounding errors. */
const PLACES = 24;
const ONE = 10n ** 24n;
export type Dec = bigint;

export function dec(v: string | number): Dec {
  const m = /^([+-]?)(\d*)\.?(\d*)(?:e([+-]?\d+))?$/i.exec(String(v).trim());
  if (!m || !(m[2] || m[3])) throw new RangeError('not a number');
  const shift = PLACES - m[3]!.length + Number(m[4] ?? 0);
  const digits = BigInt(m[2]! + m[3]!);
  const value = shift >= 0 ? digits * 10n ** BigInt(shift) : digits / 10n ** BigInt(-shift);
  return m[1] === '-' ? -value : value;
}
export const mul = (a: Dec, b: Dec): Dec => (a * b) / ONE;
export const div = (a: Dec, b: Dec): Dec => (a * ONE) / b;
export const abs = (a: Dec): Dec => (a < 0n ? -a : a);
export const num = (a: Dec): number => Number(str(a));
export function str(a: Dec): string {
  const s = abs(a).toString().padStart(PLACES + 1, '0');
  const frac = s.slice(-PLACES).replace(/0+$/, '');
  return `${a < 0n ? '-' : ''}${s.slice(0, -PLACES)}${frac && '.'}${frac}`;
}
/** Money has eight places, rounded half to even. */
export function money(a: Dec): Dec {
  const unit = 10n ** 16n;
  const n = abs(a);
  const rest = n % unit;
  let q = n / unit;
  if (rest * 2n > unit || (rest * 2n === unit && q % 2n === 1n)) q += 1n;
  return (a < 0n ? -q : q) * unit;
}
/** Quantities have ten places and are rounded down, so an order never costs more than intended. */
export const units = (a: Dec): Dec => a - (a % 10n ** 14n);
export const ZERO = 0n;
