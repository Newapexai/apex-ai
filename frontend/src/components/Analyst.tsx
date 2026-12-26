import { ArrowUp, Plus, Square } from 'lucide-react';
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { api, streamLines } from '@/api/client';
import { PHONE } from '@/lib/phone';
import { useAiStatus } from '@/api/hooks';
import type { AiAnswer, AskEvent, Asset, Item, Report } from '@/api/types';
import { annotate } from '@/lib/annotate';
import { ago, dateTime, plural } from '@/lib/format';
import { useNow } from '@/lib/ui-settings';
import { Failure } from './data';
import { cx, IconButton } from './ui';

interface Turn {
  key: number;
  question: string;
  report?: Report;
  draft: string;
  ai?: AiAnswer | null;
  reason?: string;
  error?: Error;
  running: boolean;
}
interface Chat {
  turns: Turn[];
  conversation: number | null;
  running: boolean;
  context: Asset | null;
  setContext: (a: Asset | null) => void;
  ask: (q: string) => void;
  stop: () => void;
  fresh: () => void;
  open: (id: number) => Promise<void>;
}
const Ctx = createContext<Chat>(null!);
export const useAnalyst = () => useContext(Ctx);

/** The conversation lives above the pages, so it goes on while the user looks around. */
export function AnalystProvider({ children }: { children: ReactNode }) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [conversation, setConversation] = useState<number | null>(null);
  const [context, setContext] = useState<Asset | null>(null);
  const abort = useRef<AbortController | null>(null);
  const next = useRef(1);
  const client = useQueryClient();
  const running = turns.some((t) => t.running);

  const ask = useCallback(
    (question: string) => {
      const text = question.trim();
      if (text.length < 2 || abort.current) return;
      const control = (abort.current = new AbortController());
      const key = next.current++;
      const patch = (change: (t: Turn) => Turn) => setTurns((all) => all.map((t) => (t.key === key ? change(t) : t)));
      setTurns((all) => [...all, { key, question: text, draft: '', running: true }]);
      streamLines<AskEvent>(
        'analyst/ask',
        { question: text, conversation_id: conversation, asset_id: context?.id ?? null },
        (e) => {
          if (e.type === 'report') {
            setConversation(e.conversation_id);
            patch((t) => ({ ...t, report: e.report }));
          } else if (e.type === 'delta') patch((t) => ({ ...t, draft: t.draft + e.text }));
          else if (e.type === 'done') patch((t) => ({ ...t, ai: e.ai, reason: e.reason }));
          else patch((t) => ({ ...t, error: new Error(e.message) }));
        },
        control.signal,
      )
        .catch((error: Error) => patch((t) => (error.name === 'AbortError' ? { ...t, reason: 'Stopped' } : { ...t, error })))
        .finally(() => {
          abort.current = null;
          patch((t) => ({ ...t, running: false }));
          void client.invalidateQueries({ queryKey: ['conversations'] });
        });
    },
    [conversation, context, client],
  );
  const stop = useCallback(() => abort.current?.abort(), []);
  const fresh = useCallback(() => (stop(), setTurns([]), setConversation(null)), [stop]);
  const open = useCallback(
    async (id: number) => {
      stop();
      const c = await api<{ messages: { role: string; payload: { text?: string; report?: Report; ai?: AiAnswer | null } }[] }>(`analyst/conversations/${id}`);
      const list: Turn[] = [];
      for (const m of c.messages) {
        if (m.role === 'user') list.push({ key: next.current++, question: m.payload.text ?? '', draft: '', running: false });
        else if (list.length) Object.assign(list[list.length - 1]!, { report: m.payload.report, ai: m.payload.ai, draft: m.payload.ai?.text ?? '' });
      }
      setTurns(list);
      setConversation(id);
    },
    [stop],
  );
  const value = useMemo(() => ({ turns, conversation, running, context, setContext, ask, stop, fresh, open }), [turns, conversation, running, context, ask, stop, fresh, open]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

/* ---- the four kinds of statements ---- */
const KINDS = {
  fact: { word: 'Facts', help: 'Reported by a data provider' },
  calculation: { word: 'Calculations', help: 'Computed here from reported data' },
  interpretation: { word: 'Interpretation', help: 'A reading of the numbers. It can be wrong.' },
  unknown: { word: 'Unknown', help: 'No source or calculation answers this' },
};
export type Mark = keyof typeof KINDS;

export function StatementMark({ kind, size = 11 }: { kind: Mark; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 12 12" aria-hidden className={cx('shrink-0', kind === 'interpretation' ? 'text-brass' : kind === 'unknown' ? 'text-faint' : 'text-ink')}>
      {kind === 'fact' && <rect x="1.5" y="1.5" width="9" height="9" rx="1" fill="currentColor" />}
      {kind === 'calculation' && <path d="M1.5 4h9M1.5 8h9" stroke="currentColor" strokeWidth="2" />}
      {kind === 'interpretation' && <path d="M6 .9 11.1 6 6 11.1.9 6z" fill="none" stroke="currentColor" strokeWidth="1.6" />}
      {kind === 'unknown' && <circle cx="6" cy="6" r="4.4" fill="none" stroke="currentColor" strokeWidth="1.5" strokeDasharray="2 2" />}
    </svg>
  );
}
function Section({ kind, children, note }: { kind: Mark; children: ReactNode; note?: ReactNode }) {
  return (
    <section className="border-t border-line pt-2">
      <h4 className="mb-1 flex items-baseline gap-1.5 text-xs font-semibold" title={KINDS[kind].help}>
        <span className="self-center">
          <StatementMark kind={kind} />
        </span>
        {KINDS[kind].word}
        <span className="font-normal text-faint">{note ?? KINDS[kind].help}</span>
      </h4>
      {children}
    </section>
  );
}

function Items({ items, lit, short }: { items: Item[]; lit: string | null; short: number }) {
  const [all, setAll] = useState(false);
  const now = useNow();
  const forced = lit !== null && items.findIndex((i) => i.id === lit) >= short;
  const list = all || forced ? items : items.slice(0, short);
  return (
    <>
      <ul>
        {list.map((i) => (
          <li key={i.id} id={i.id} className={cx('-mx-1 flex gap-2 rounded-sm px-1 py-0.5 text-sm transition-colors', lit === i.id && 'bg-brass-deep')}>
            <span className="dense w-6 shrink-0 text-2xs leading-5 text-faint">{i.id}</span>
            <span className="min-w-0 flex-1">
              <span className="text-soft">
                {i.subject} {i.label}:{' '}
              </span>
              <span className="break-words">{i.text}</span>
              {(i.source || i.as_of) && i.source !== 'Definition' && (
                <span className={cx('dense ml-1.5 text-2xs', i.status === 'stale' ? 'text-warn' : 'text-faint')} title={i.as_of ? dateTime(i.as_of) : undefined}>
                  {[i.source, i.as_of && i.kind === 'fact' ? ago(i.as_of, now) : '', i.status === 'stale' ? 'stale' : ''].filter(Boolean).join(' · ')}
                </span>
              )}
            </span>
          </li>
        ))}
      </ul>
      {items.length > short && !forced && (
        <button type="button" onClick={() => setAll(!all)} className="ml-8 text-xs text-soft underline decoration-edge underline-offset-2 hover:text-ink">
          {all ? 'Show fewer' : `Show ${items.length - short} more`}
        </button>
      )}
    </>
  );
}

function Cite({ ids, onPoint, bad }: { ids: string[]; onPoint: (id: string | null) => void; bad?: string[] }) {
  return (
    <>
      {ids.map((id) => (
        <button
          key={id}
          type="button"
          onMouseEnter={() => onPoint(id)}
          onMouseLeave={() => onPoint(null)}
          onFocus={() => onPoint(id)}
          onBlur={() => onPoint(null)}
          onClick={() => onPoint(id)}
          aria-label={`Evidence ${id}`}
          className={cx('dense mx-0.5 rounded-sm px-1 align-[1px] text-2xs', bad?.includes(id) ? 'bg-bad/20 text-bad' : 'bg-hover text-soft hover:text-ink')}
        >
          {id}
        </button>
      ))}
    </>
  );
}

function ModelText({ turn, onPoint }: { turn: Turn; onPoint: (id: string | null) => void }) {
  const ai = turn.ai;
  const text = ai?.text ?? turn.draft;
  if (!text && !turn.running) return null;
  return (
    <div className="mt-2 rounded-md bg-raised px-3 py-2">
      <p className="mb-1 text-2xs text-faint">{ai ? `Written by ${ai.model} on this PC, ${dateTime(ai.generated_at)}` : 'The local model is writing'}</p>
      {text ? (
        <p className="text-sm whitespace-pre-wrap">
          {annotate(text, ai?.check).map((p, i) =>
            p.kind === 'text' ? (
              <span key={i}>{p.text}</span>
            ) : p.kind === 'cite' ? (
              <Cite key={i} ids={p.ids} onPoint={onPoint} bad={ai?.check.bad_citations} />
            ) : (
              <mark key={i} title="This number is not in the evidence. Do not rely on it." className="bg-transparent text-bad underline decoration-wavy underline-offset-3">
                {p.text}
              </mark>
            ),
          )}
          {turn.running && <span className="pulse ml-0.5 inline-block h-3.5 w-1.5 translate-y-0.5 bg-brass" />}
        </p>
      ) : (
        <div className="skeleton h-4 w-3/5" />
      )}
      {ai && <Verdict check={ai.check} stopped={ai.stopped} />}
    </div>
  );
}
function Verdict({ check, stopped }: { check: AiAnswer['check']; stopped: string }) {
  const n = check.unverified.length;
  return (
    <p className={cx('mt-2 border-t border-line pt-1.5 text-xs', n || check.bad_citations.length ? 'text-bad' : 'text-soft')}>
      {stopped && `${stopped}. `}
      {n > 0 && `${plural(n, 'number is', 'numbers are')} not in the evidence and ${n === 1 ? 'is' : 'are'} marked in red. `}
      {check.bad_citations.length > 0 && `Points to evidence that does not exist: ${check.bad_citations.join(', ')}. `}
      {!n && !check.bad_citations.length && (check.numbers_checked ? `All ${check.numbers_checked} numbers match the evidence. ` : 'No figures to check. ')}
      {!check.citations.length && 'The text cites no evidence.'}
    </p>
  );
}

function Answer({ turn }: { turn: Turn }) {
  const [lit, setLit] = useState<string | null>(null);
  const r = turn.report;
  if (turn.error && !r) return <Failure error={turn.error} />;
  if (!r) return <div className="skeleton h-20" />;
  return (
    <article className="space-y-2.5">
      <h3 className="text-md leading-snug font-semibold">{r.headline}</h3>
      <Section kind="interpretation" note={PHONE ? 'By fixed rules. It can be wrong.' : 'Fixed rules, then the local model'}>
        {r.readings.length ? (
          <ul className="space-y-1">
            {r.readings.map((x, i) => (
              <li key={i} className="text-sm">
                {x.text}
                <Cite ids={x.basis} onPoint={setLit} />
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-soft">The numbers do not support a reading.</p>
        )}
        <ModelText turn={turn} onPoint={setLit} />
        {turn.reason && !turn.ai && !turn.running && (!PHONE || turn.reason === 'Stopped') && <p className="mt-1.5 text-xs text-faint">No text from a local model: {turn.reason}</p>}
      </Section>
      {r.facts.length > 0 && (
        <Section kind="fact">
          <Items items={r.facts} lit={lit} short={5} />
        </Section>
      )}
      {r.calculations.length > 0 && (
        <Section kind="calculation">
          <Items items={r.calculations} lit={lit} short={6} />
        </Section>
      )}
      {r.unknown.length > 0 && (
        <Section kind="unknown">
          <Items items={r.unknown} lit={lit} short={4} />
        </Section>
      )}
    </article>
  );
}

const suggestions = (a: Asset | null) =>
  a
    ? [`Why did ${a.symbol} move today?`, `How risky is ${a.symbol}?`, `What if ${a.symbol} drops 20%?`, `Compare ${a.symbol} with ${a.symbol === 'BTC' ? 'ETH' : 'BTC'}`]
    : ['What is going on in the market?', 'How is my paper portfolio doing?', 'Why did Bitcoin move today?', 'What did the scanner find?', 'What does RSI mean?'];

/** Conversation and input field. The side panel and the analyst page both use it. */
export function AnalystChat({ className }: { className?: string }) {
  const { turns, running, context, ask, stop, fresh } = useAnalyst();
  const [text, setText] = useState('');
  const status = useAiStatus().data;
  const log = useRef<HTMLDivElement>(null);
  const count = turns.length;
  // Show the new question at the top; the answer grows below it.
  useEffect(() => {
    if (count) log.current?.lastElementChild?.previousElementSibling?.scrollIntoView({ block: 'start' });
  }, [count]);
  const send = () => {
    if (running || text.trim().length < 2) return;
    ask(text);
    setText('');
  };
  return (
    <div className={cx('flex min-h-0 flex-col', className)}>
      <div ref={log} className="min-h-0 flex-1 overflow-y-auto px-(--pad) pb-4" aria-live="polite" aria-busy={running}>
        {!count && (
          <div className="py-3">
            <p className="text-sm text-soft">Ask about a coin, a stock, the market or your paper portfolio. Facts, calculations and interpretation stay apart in every answer.</p>
            <ul className="mt-3 space-y-1.5">
              {suggestions(context).map((q) => (
                <li key={q}>
                  <button type="button" onClick={() => ask(q)} className="w-full rounded-md border border-line px-3 py-2 text-left text-sm hover:border-edge hover:bg-hover">
                    {q}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
        {turns.map((t) => (
          <div key={t.key} className="scroll-mt-2 pt-3">
            <p className="mb-2 ml-6 rounded-md bg-brass-deep px-3 py-1.5 text-sm break-words">{t.question}</p>
            <Answer turn={t} />
          </div>
        ))}
        <div />
      </div>
      <form className="border-t border-line p-2" onSubmit={(e) => (e.preventDefault(), send())}>
        <div className="flex items-end gap-1.5 rounded-md border border-edge bg-ground p-1 focus-within:border-brass">
          {count > 0 && (
            <IconButton label="New conversation" onClick={fresh}>
              <Plus size={16} />
            </IconButton>
          )}
          <textarea
            rows={1}
            aria-label="Question"
            placeholder={context ? `Ask about ${context.symbol}` : 'Ask the analyst'}
            maxLength={1000}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                send();
              }
            }}
            className="field-sizing-content max-h-32 min-h-8 flex-1 resize-none bg-transparent px-2 py-1.5 text-sm outline-none placeholder:text-faint pointer-coarse:min-h-11"
          />
          {running ? (
            <IconButton label="Stop" onClick={stop}>
              <Square size={14} fill="currentColor" />
            </IconButton>
          ) : (
            <button type="submit" aria-label="Ask" disabled={text.trim().length < 2} className="flex size-8 items-center justify-center rounded-md bg-brass text-on-brass disabled:bg-raised disabled:text-faint pointer-coarse:size-11">
              <ArrowUp size={17} />
            </button>
          )}
        </div>
        <p className="mt-1.5 px-1 text-2xs text-faint">
          {status?.available ? `Local model ${status.model}. ` : PHONE ? 'Works from fixed rules on this phone. Not investment advice.' : 'Works from rules; no local model. '}
          {!PHONE && !status?.available && (
            <Link to="/settings#ai" className="underline underline-offset-2 hover:text-ink">
              Set one up
            </Link>
          )}
          {status?.available && 'Not investment advice.'}
        </p>
      </form>
    </div>
  );
}
