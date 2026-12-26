import type { AiAnswer } from '@/api/types';

export type Piece = { kind: 'text'; text: string } | { kind: 'cite'; ids: string[] } | { kind: 'unverified'; text: string };

/** Splits a model's answer into plain text, citations and the numbers that the check could not find in the evidence. */
export function annotate(text: string, check?: AiAnswer['check']): Piece[] {
  const marks: { start: number; end: number; piece: Piece }[] = [];
  for (const m of text.matchAll(/\[([FCU]\d+(?:\s*[,;]\s*[FCU]\d+)*)\]/g))
    marks.push({ start: m.index, end: m.index + m[0].length, piece: { kind: 'cite', ids: m[1]!.split(/\s*[,;]\s*/) } });
  for (const u of check?.unverified ?? []) marks.push({ start: u.start, end: u.end, piece: { kind: 'unverified', text: text.slice(u.start, u.end) } });
  marks.sort((a, b) => a.start - b.start);
  const out: Piece[] = [];
  let at = 0;
  for (const m of marks) {
    if (m.start < at) continue;
    if (m.start > at) out.push({ kind: 'text', text: text.slice(at, m.start) });
    out.push(m.piece);
    at = m.end;
  }
  if (at < text.length) out.push({ kind: 'text', text: text.slice(at) });
  return out;
}
