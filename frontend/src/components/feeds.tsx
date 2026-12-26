import { ExternalLink } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { Mover, Quote, ScanRow, Story } from '@/api/types';
import { ago, idName } from '@/lib/format';
import { useNow } from '@/lib/ui-settings';
import { AssetName, assetPath } from './assets';
import { Change, Price } from './data';
import { Sparkline } from './Sparkline';
import { cx } from './ui';

type Headline = Pick<Story, 'url' | 'title' | 'source' | 'published_at'> & Partial<Story>;

export function StoryLine({ story: s, detail }: { story: Headline; detail?: boolean }) {
  const now = useNow();
  return (
    <article className="border-b border-line py-2 last:border-0">
      <h3 className={cx('leading-snug font-medium', detail ? 'text-md' : 'text-sm')}>
        <a href={s.url} target="_blank" rel="noreferrer noopener" className="hover:text-brass">
          {s.title}
          <ExternalLink size={11} aria-label="opens the original article" className="ml-1 inline text-faint" />
        </a>
      </h3>
      {detail && s.summary && <p className="mt-0.5 line-clamp-2 max-w-[80ch] text-sm text-soft">{s.summary}</p>}
      <p className="dense mt-0.5 flex flex-wrap gap-x-2.5 text-xs text-faint">
        <span className="text-soft">{s.source}</span>
        <time>{ago(s.published_at ?? s.fetched_at ?? null, now)}</time>
        {s.relevance && (
          <span className={cx(s.relevance.level === 'high' && 'font-semibold text-brass')} title={s.relevance.reason}>
            {{ high: 'High relevance', medium: 'Medium relevance', low: 'Low relevance' }[s.relevance.level]}
          </span>
        )}
        {detail && s.relevance && <span>{s.relevance.reason}</span>}
        {s.also && s.also.length > 0 && (
          <span title={s.also.map((a) => a.source).join(', ')}>
            also in {s.also.length} other {s.also.length === 1 ? 'source' : 'sources'}
          </span>
        )}
        {detail &&
          s.assets?.map((a) => (
            <Link key={a} to={assetPath(a)} className="text-soft underline decoration-edge underline-offset-2 hover:text-ink">
              {idName(a)}
            </Link>
          ))}
      </p>
    </article>
  );
}

/** One line per asset: name, shape of the last days, price and change. */
export function QuoteLine({ id, symbol, name, image, price, change, sparkline, error }: { id: string; symbol: string; name: string; image?: string | null; price?: number | null; change?: number | null; sparkline?: number[]; error?: string }) {
  return (
    <li className="@container relative -mx-1 flex min-h-8 items-center gap-2 rounded-sm border-b border-line px-1 text-sm last:border-0 hover:bg-hover pointer-coarse:min-h-11">
      <span className="dense min-w-0 flex-1">
        <AssetName id={id} symbol={symbol} name={name} image={image} />
      </span>
      {sparkline && sparkline.length > 1 && <span className="@max-[17rem]:hidden"><Sparkline data={sparkline} width={56} height={18} /></span>}
      {error ? (
        <span className="text-xs text-warn" title={error}>
          no price
        </span>
      ) : (
        <span className="dense flex items-baseline justify-end gap-2 text-right">
          <Price value={price} points={id.startsWith('index:')} />
          <Change value={change} className="w-15" />
        </span>
      )}
    </li>
  );
}

export function MoverList({ rows, empty }: { rows: Mover[]; empty: string }) {
  if (!rows.length) return <p className="py-2 text-sm text-soft">{empty}</p>;
  return (
    <ul>
      {rows.map((r) => (
        <QuoteLine key={r.asset_id} id={r.asset_id} symbol={r.symbol} name={r.name} price={r.price} change={r.change} />
      ))}
    </ul>
  );
}

export const quoteProps = (q: Quote | { error: string } | undefined) => (!q ? {} : 'error' in q ? { error: q.error } : { price: q.price, change: q.change_pct });

const WAY = { up: 'text-up', down: 'text-down', neutral: 'text-soft', mixed: 'text-soft' };
export function ScanLine({ row }: { row: ScanRow }) {
  const top = row.factors.filter((f) => f.points > 0)[0];
  return (
    <li className="relative -mx-1 flex min-h-8 items-center gap-3 rounded-sm border-b border-line px-1 text-sm last:border-0 hover:bg-hover pointer-coarse:min-h-11">
      <span className="dense w-7 text-right font-semibold">{row.score.toFixed(0)}</span>
      <span className="dense w-28 shrink-0">
        <AssetName id={row.asset.id} symbol={row.asset.symbol} name="" />
      </span>
      <span className="min-w-0 flex-1 truncate text-soft">{top?.text}</span>
      <span className={cx('text-xs', WAY[row.direction])}>{row.direction}</span>
    </li>
  );
}
