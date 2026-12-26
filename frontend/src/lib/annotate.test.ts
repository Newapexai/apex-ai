import { describe, expect, it } from 'vitest';
import { annotate } from './annotate';

const check = (unverified: { text: string; start: number; end: number }[]) => ({ numbers_checked: 1, unverified, citations: [], bad_citations: [], grounded: false });

describe('annotate', () => {
  it('finds citations, also several in one pair of brackets', () => {
    expect(annotate('Up [F1] and [C2, C3].')).toEqual([
      { kind: 'text', text: 'Up ' },
      { kind: 'cite', ids: ['F1'] },
      { kind: 'text', text: ' and ' },
      { kind: 'cite', ids: ['C2', 'C3'] },
      { kind: 'text', text: '.' },
    ]);
  });
  it('marks numbers that failed the check', () => {
    const text = 'Heading to 105,000 soon';
    expect(annotate(text, check([{ text: '105,000', start: 11, end: 18 }]))[1]).toEqual({ kind: 'unverified', text: '105,000' });
  });
  it('returns the text unchanged when put together', () => {
    const text = 'A [F1] b 12 c [U1]';
    const joined = annotate(text, check([{ text: '12', start: 9, end: 11 }])).map((p) => (p.kind === 'cite' ? `[${p.ids.join(', ')}]` : p.text));
    expect(joined.join('')).toBe(text);
  });
});
