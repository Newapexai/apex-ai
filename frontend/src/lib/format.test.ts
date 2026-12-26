import { describe, expect, it } from 'vitest';
import { ago, big, direction, money, num, pct, price, quantity, span, utcDate } from './format';

describe('format', () => {
  it('keeps the digits that matter in prices', () => {
    expect([97412.554, 12.5, 1.23456, 0.01234, 0.00012346, 0].map((v) => price(v))).toEqual(['$97,412.55', '$12.50', '$1.2346', '$0.01234', '$0.0001235', '$0']);
    expect(price(0.00000001234)).toBe('$0.0₇1234');
    expect(price(0.0000999)).toBe('$0.0₄9990');
    expect(price(-3)).toBe('−$3.00');
  });
  it('never invents a value for missing data', () => {
    for (const f of [price, big, money, pct, num]) for (const v of [null, undefined, NaN, Infinity]) expect(f(v)).toBe('–');
    expect(quantity(null)).toBe('–');
    expect(ago(null)).toBe('never');
  });
  it('shortens large amounts', () => {
    expect([1.93e12, 45.6e9, 123.4e6, 8500, 42, 0].map((v) => big(v))).toEqual(['$1.93T', '$45.6B', '$123M', '$8.50K', '$42', '$0']);
  });
  it('signs changes and does not sign zero', () => {
    expect([1.234, -1.234, 0.001, -0.001].map((v) => pct(v))).toEqual(['+1.23%', '−1.23%', '0.00%', '0.00%']);
    expect([5, -5, 0].map((v) => money(v, true))).toEqual(['+$5.00', '−$5.00', '$0.00']);
    expect([0.001, 1, -1, null].map(direction)).toEqual(['flat', 'up', 'down', 'flat']);
  });
  it('shows quantities without losing small ones', () => {
    expect(quantity('0.0382900941')).toBe('0.03829009');
    expect(quantity('2500000')).toBe('2.50M');
  });
  it('describes time', () => {
    expect([5, 65, 7200, 200000].map(span)).toEqual(['5 s', '1 min', '2 h', '2 d']);
    expect(ago(990, 1000)).toBe('10 s ago');
    expect(utcDate(1798156800)).toBe('25 Dec 2026');
  });
});
