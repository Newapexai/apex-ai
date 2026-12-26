import { RotateCw, TriangleAlert } from 'lucide-react';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { ApiError } from '@/api/client';
import type { Query } from '@/api/hooks';
import type { Kind, Provenance, Status } from '@/api/types';
import { ago, dateTime, direction, pct, price } from '@/lib/format';
import { useNow } from '@/lib/ui-settings';
import { Button, cx } from './ui';

/* ---- provenance: every number on screen says where it comes from and how old it is ---- */
const WORD: Record<Status, string> = { live: 'live', delayed: 'delayed', cached: 'cached', stale: 'stale', saved: 'saved' };

export function Freshness({ of, className, compact }: { of: Provenance | null | undefined; className?: string; compact?: boolean }) {
  const now = useNow();
  if (!of) return null;
  const at = of.as_of ?? of.fetched_at;
  const detail = [
    `Source: ${of.source}${of.synthetic ? ' (simulated)' : ''}`,
    of.as_of ? `Data from ${dateTime(of.as_of)}` : `Received ${dateTime(of.fetched_at)}`,
    of.delay_minutes ? `Delayed by about ${of.delay_minutes} minutes` : '',
    of.status === 'stale' ? 'The source does not answer. This is the last known value.' : '',
    of.status === 'saved' ? 'Saved with the app, not live' : '',
    of.note,
  ].filter(Boolean);
  return (
    <span title={detail.join('\n')} className={cx('dense inline-flex items-center gap-1.5 text-2xs whitespace-nowrap', of.status === 'stale' ? 'text-warn' : 'text-faint', className)}>
      <StatusGlyph status={of.status} />
      {!compact && <span>{of.source}</span>}
      <span>
        {of.status === 'live' ? '' : `${WORD[of.status]} · `}
        {ago(at, now)}
      </span>
      <span className="sr-only">{detail.join('. ')}</span>
    </span>
  );
}

/** Filled: live. Half: delayed or cached. Outline: stale. The shape carries the meaning, not only the colour. */
function StatusGlyph({ status }: { status: Status }) {
  return (
    <svg width="8" height="8" viewBox="0 0 8 8" aria-hidden className={status === 'stale' ? 'text-warn' : status === 'live' ? 'text-brass' : 'text-soft'}>
      <circle cx="4" cy="4" r="3.25" fill={status === 'live' ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth="1.2" />
      {(status === 'delayed' || status === 'cached' || status === 'saved') && <path d="M4 .75a3.25 3.25 0 0 0 0 6.5z" fill="currentColor" />}
    </svg>
  );
}

/* ---- numbers ---- */
const COLOR = { up: 'text-up', down: 'text-down', flat: 'text-soft' };

export function Change({ value, digits = 2, className, arrow }: { value: number | null | undefined; digits?: number; className?: string; arrow?: boolean }) {
  const d = direction(value);
  return (
    <span className={cx('whitespace-nowrap', COLOR[d], className)}>
      {arrow && d !== 'flat' && <Arrow down={d === 'down'} />}
      {pct(value, true, digits)}
    </span>
  );
}
export function Arrow({ down }: { down?: boolean }) {
  return (
    <svg width="8" height="8" viewBox="0 0 8 8" aria-hidden className={cx('mr-1 inline-block align-baseline', down && 'rotate-180')}>
      <path d="M4 1 7.5 7h-7z" fill="currentColor" />
    </svg>
  );
}

/** A price that marks its own changes for a moment. */
export function Price({ value, points, className }: { value: number | null | undefined; /** An index counts points, not dollars. */ points?: boolean; className?: string }) {
  const last = useRef(value);
  const [flash, setFlash] = useState('');
  useEffect(() => {
    const before = last.current;
    last.current = value;
    if (before == null || value == null || before === value) return;
    setFlash(value > before ? 'flash-up' : 'flash-down');
    const t = setTimeout(() => setFlash(''), 900);
    return () => clearTimeout(t);
  }, [value]);
  return <span className={cx('rounded-sm whitespace-nowrap', flash, className)}>{price(value, points ? '' : '$')}</span>;
}

export function Stat({ label, children, note }: { label: string; children: ReactNode; note?: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-soft">{label}</dt>
      <dd className="dense text-md">{children}</dd>
      {note && <dd className="text-2xs text-faint">{note}</dd>}
    </div>
  );
}

/** Label on the left, value on the right. */
export function Line({ label, children, title }: { label: ReactNode; children: ReactNode; title?: string }) {
  return (
    <div className="flex min-h-7 items-baseline justify-between gap-3 border-b border-line py-1 text-sm last:border-0" title={title}>
      <dt className="text-soft">{label}</dt>
      <dd className="dense text-right">{children}</dd>
    </div>
  );
}

/* ---- surfaces ---- */
export function Panel({ title, aside, footer, children, className, flush, id }: { title?: ReactNode; aside?: ReactNode; footer?: ReactNode; children: ReactNode; className?: string; flush?: boolean; id?: string }) {
  return (
    <section id={id} className={cx('flex min-w-0 flex-col rounded-lg border border-line bg-panel', className)}>
      {title && (
        <header className="flex min-h-9 shrink-0 flex-wrap items-center justify-between gap-x-3 gap-y-0.5 px-(--pad) pt-2 pb-1">
          <h2 className="text-sm">{title}</h2>
          {aside}
        </header>
      )}
      <div className={cx('min-h-0 min-w-0 flex-1', !flush && 'px-(--pad) pb-(--pad)', !title && !flush && 'pt-(--pad)')}>{children}</div>
      {footer && <footer className="border-t border-line px-(--pad) py-2 text-xs text-faint">{footer}</footer>}
    </section>
  );
}

/** `intro` explains the page. A phone shows it only when it matters for using the page safely (`important`). */
export function Page({ title, intro, important, actions, wideActions, children }: { title: string; intro?: ReactNode; important?: boolean; actions?: ReactNode; wideActions?: boolean; children: ReactNode }) {
  useEffect(() => {
    document.title = `${title} · APEX AI`;
  }, [title]);
  return (
    <div className="mx-auto max-w-[110rem] p-3 md:p-4">
      <header className="mb-3 flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
        <div>
          <h1 className="wide text-xl">{title}</h1>
          {intro && <p className={cx('max-w-[75ch] text-sm text-soft', !important && 'max-md:hidden')}>{intro}</p>}
        </div>
        {actions && <div className={cx('flex flex-wrap items-center gap-2', wideActions && 'max-md:w-full')}>{actions}</div>}
      </header>
      {children}
    </div>
  );
}

/* ---- states ---- */
export function Loading({ rows = 4, className }: { rows?: number; className?: string }) {
  return (
    <div role="status" className={cx('space-y-2.5 py-1', className)}>
      <span className="sr-only">Loading</span>
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="skeleton h-4" style={{ width: `${92 - ((i * 17) % 40)}%` }} />
      ))}
    </div>
  );
}

export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex h-full min-h-24 flex-col items-start justify-center gap-1 py-3">
      <p className="text-sm font-semibold">{title}</p>
      {children && <p className="max-w-[60ch] text-sm text-soft">{children}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

export function Failure({ error, retry }: { error: Error; retry?: () => void }) {
  const reasons = error instanceof ApiError ? error.reasons : [];
  return (
    <div role="alert" className="flex h-full min-h-24 flex-col items-start justify-center gap-1 py-3">
      <p className="flex items-center gap-1.5 text-sm font-semibold text-warn">
        <TriangleAlert size={15} aria-hidden /> {error.message}
      </p>
      {reasons.length > 0 && (
        <details className="text-xs text-soft">
          <summary>What was tried</summary>
          <ul className="mt-1 list-disc pl-4 break-words">
            {reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </details>
      )}
      {retry && (
        <Button className="mt-2" icon={<RotateCw size={14} />} onClick={retry}>
          Try again
        </Button>
      )}
    </div>
  );
}

/** Loading, failed or ready. A failed refresh keeps the last data, whose age stays visible. */
export function Load<D>({ query, rows, children }: { query: Query<D>; rows?: number; children: (data: D) => ReactNode }) {
  if (query.data !== undefined) return <>{children(query.data)}</>;
  if (query.error) return <Failure error={query.error} retry={() => void query.refetch()} />;
  return <Loading rows={rows} />;
}

export function Notice({ children, tone = 'info' }: { children: ReactNode; tone?: 'info' | 'warn' }) {
  return <p className={cx('rounded-md border px-3 py-2 text-sm', tone === 'warn' ? 'border-warn/50 text-warn' : 'border-line bg-raised text-soft')}>{children}</p>;
}

/* ---- identity ---- */
const KIND: Record<Kind, string> = { crypto: 'Crypto', stock: 'Stock', etf: 'ETF', index: 'Index', dex: 'DEX token' };
export const kindOf = (id: string) => id.split(':')[0] as Kind;
export const kindLabel = (id: string) => KIND[kindOf(id)];

export function AssetIcon({ image, symbol, size = 20 }: { image?: string | null; symbol: string; size?: number }) {
  const [failed, setFailed] = useState(false);
  if (image && !failed)
    return <img src={image} alt="" width={size} height={size} loading="lazy" referrerPolicy="no-referrer" onError={() => setFailed(true)} className="shrink-0 rounded-full bg-raised" style={{ width: size, height: size }} />;
  return (
    <span aria-hidden className="dense inline-flex shrink-0 items-center justify-center rounded-full bg-raised font-semibold text-soft" style={{ width: size, height: size, fontSize: size * 0.42 }}>
      {symbol.replace(/^\^/, '').slice(0, 2)}
    </span>
  );
}
