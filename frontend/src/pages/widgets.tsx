import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { useAlerts, useAsset, useCandles, useCorrelation, useCrypto, useGlobal, useIndices, useMovers, useNews, usePerformance, usePortfolio, useQuotes, useScanner, useSentiment, useStatus, useTrending, useVolatility, useWatchlists } from '@/api/hooks';
import type { WidgetState } from '@/api/types';
import { AssetIcon, Change, Empty, Failure, Freshness, Load, Price, Stat } from '@/components/data';
import { assetPath } from '@/components/assets';
import { Breadth, LineChart, LINES, RangeBar } from '@/components/charts';
import { CorrelationTable } from '@/components/Correlation';
import { MoverList, QuoteLine, quoteProps, ScanLine, StoryLine } from '@/components/feeds';
import { Sparkline } from '@/components/Sparkline';
import { closedWhy, ago, big, date, money, num, pct } from '@/lib/format';
import { useNow, usePhone } from '@/lib/ui-settings';
import { useMemo } from 'react';

type Size = WidgetState['size'];
export interface Widget {
  title: string;
  /** Page with the full view. */
  to?: string;
  size: Size;
  body: (size: Size) => ReactNode;
  aside?: () => ReactNode;
}

const dollars = (v: number) => money(v);
const More = ({ to, children }: { to: string; children: ReactNode }) => (
  <Link to={to} className="text-xs text-soft underline decoration-edge underline-offset-2 hover:text-ink">
    {children}
  </Link>
);

function Portfolio() {
  const q = usePortfolio();
  const perf = usePerformance();
  const sets = useMemo(() => [{ label: 'Simulated equity', color: LINES[0], data: (perf.data?.equity ?? []).map((e) => ({ ts: e.ts, value: e.equity })) }], [perf.data]);
  return (
    <Load query={q}>
      {(p) => (
        <div className="grid h-full gap-x-8 gap-y-3 md:grid-cols-[minmax(17rem,1fr)_2fr]">
          <div>
            <p className="text-xs text-soft">Simulated equity</p>
            <p className="dense text-2xl font-semibold">{money(p.equity)}</p>
            <p className="text-sm">
              <Change value={p.day_change_pct} arrow /> <span className="text-soft">today ({money(p.day_change, true)})</span>
            </p>
            <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-2">
              <Stat label="Virtual cash">{money(p.cash)}</Stat>
              <Stat label="In positions">{money(p.positions_value)}</Stat>
              <Stat label="Since the start">
                <Change value={p.total_return_pct} />
              </Stat>
              <Stat label="Largest fall">{pct(perf.data?.max_drawdown)}</Stat>
            </dl>
            {!p.complete && <p className="mt-2 text-xs text-warn">Some prices are missing. Those positions count at their last fill price.</p>}
          </div>
          {(perf.data?.equity.length ?? 0) > 2 ? (
            <LineChart sets={sets} format={dollars} height="h-40" label="Simulated equity over time" />
          ) : (
            <Empty title="Your equity curve starts here" action={<More to="/paper">Open paper trading</More>}>
              Make a first simulated trade. The value of the account is then recorded every 15 minutes.
            </Empty>
          )}
        </div>
      )}
    </Load>
  );
}

function Coin({ id }: { id: string }) {
  const info = useAsset(id);
  const candles = useCandles(id, '1h');
  const closes = useMemo(() => candles.data?.candles.slice(-168).map((c) => c.close) ?? [], [candles.data]);
  return (
    <Load query={info}>
      {({ asset, quote, row }) => (
        <div className="relative flex h-full flex-col">
          <div className="flex items-start gap-2.5">
            <AssetIcon symbol={asset.symbol} image={asset.image} size={28} />
            <div className="min-w-0 flex-1">
              <Link to={assetPath(id)} className="cell-link block truncate text-sm font-semibold hover:text-brass">
                {asset.name}
              </Link>
              <p className="dense text-xl font-semibold">
                <Price value={quote.price} />
              </p>
            </div>
            <Change value={quote.change_pct} arrow className="text-md max-md:text-sm" />
          </div>
          <div className="my-2 min-h-14 flex-1">
            <Sparkline data={closes} width={300} height={70} fill className="h-full w-full" />
          </div>
          <div className="dense flex flex-wrap justify-between gap-x-3 text-xs text-soft">
            <span>{closes.length > 1 ? 'Last 7 days' : ''}</span>
            {row?.market_cap != null && <span>Market value {big(row.market_cap)}</span>}
          </div>
          <Freshness of={quote.provenance} className="mt-1" />
        </div>
      )}
    </Load>
  );
}

function CryptoOverview() {
  const q = useGlobal();
  const movers = useMovers('crypto');
  return (
    <Load query={q}>
      {({ value: g, provenance }) => (
        <div className="space-y-3">
          <dl className="grid grid-cols-2 gap-x-6 gap-y-2">
            <Stat label="Total market value" note={<Change value={g.market_cap_change_24h} />}>
              {big(g.market_cap)}
            </Stat>
            <Stat label="Traded in 24 h">{big(g.volume_24h)}</Stat>
            <Stat label="Bitcoin share">{pct(g.btc_dominance, false, 1)}</Stat>
            {g.eth_dominance !== null && <Stat label="Ethereum share">{pct(g.eth_dominance, false, 1)}</Stat>}
          </dl>
          {movers.data && <Breadth up={movers.data.up} down={movers.data.down} label="coins, 24 h" />}
          <Freshness of={provenance} />
        </div>
      )}
    </Load>
  );
}

function StockOverview() {
  const q = useIndices();
  const status = useStatus().data;
  return (
    <Load query={q}>
      {(d) => (
        <>
          <ul>
            {d.rows.map((r) => (
              <QuoteLine key={r.asset_id} id={r.asset_id} symbol={r.name} name="" price={r.price} change={r.change_pct} sparkline={r.sparkline} />
            ))}
          </ul>
          <p className="mt-2 flex flex-wrap justify-between gap-2 text-xs text-soft">
            {status && <span>US market {status.market.open ? 'open' : `closed: ${closedWhy(status.market.reason)}`}</span>}
            <Freshness of={d.provenance} />
          </p>
        </>
      )}
    </Load>
  );
}

function Movers({ kind, wide }: { kind: 'crypto' | 'stock'; wide: boolean }) {
  const q = useMovers(kind, wide ? 5 : 3);
  return (
    <Load query={q}>
      {(m) => (
        <>
          <div className={wide ? 'grid gap-x-8 md:grid-cols-2' : ''}>
            <div>
              <h3 className="text-xs text-soft">Largest gains</h3>
              <MoverList rows={m.gainers} empty="Nothing rose." />
            </div>
            <div className={wide ? 'max-md:mt-1' : 'mt-1'}>
              <h3 className="text-xs text-soft">Largest losses</h3>
              <MoverList rows={m.losers} empty="Nothing fell." />
            </div>
          </div>
          <p className="mt-1.5 flex flex-wrap justify-between gap-x-3 text-2xs text-faint">
            <span>Only {m.rule}</span>
            <Freshness of={m.provenance} />
          </p>
        </>
      )}
    </Load>
  );
}

function Trending() {
  const q = useTrending();
  return (
    <Load query={q}>
      {({ value, provenance }) => (
        <>
          <ul>
            {value.slice(0, 6).map((c) => (
              <QuoteLine key={c.id} id={c.id} symbol={c.symbol} name={c.name} image={c.image} price={c.price} change={c.change_24h} />
            ))}
          </ul>
          <p className="mt-1.5 flex justify-between text-2xs text-faint">
            <span>Most searched. Not a recommendation.</span>
            <Freshness of={provenance} />
          </p>
        </>
      )}
    </Load>
  );
}

function ScanWidget({ only }: { only?: string }) {
  const q = useScanner();
  const now = useNow();
  return (
    <Load query={q}>
      {({ latest, progress }) => {
        if (!latest) return <Empty title={progress.running ? `Scanning: ${progress.done} of ${progress.total}` : 'No scan yet'}>The scanner runs every 30 minutes. The first run takes a few minutes because free data sources limit the pace.</Empty>;
        const rows = only
          ? latest.results
              .map((r) => ({ ...r, factors: r.factors.filter((f) => f.key === only && f.points > 0) }))
              .filter((r) => r.factors.length)
              .sort((a, b) => b.factors[0]!.strength - a.factors[0]!.strength)
          : latest.results;
        return (
          <>
            {rows.length ? (
              <ul>
                {rows.slice(0, 6).map((r) => (
                  <ScanLine key={r.asset.id} row={r} />
                ))}
              </ul>
            ) : (
              <p className="py-2 text-sm text-soft">Nothing stands out in the latest scan.</p>
            )}
            <p className="mt-1.5 text-2xs text-faint">
              {latest.scanned} assets checked {ago(latest.finished_at, now)}
            </p>
          </>
        );
      }}
    </Load>
  );
}

function Volatility() {
  const q = useVolatility();
  return (
    <Load query={q}>
      {({ rows }) => (
        <ul className="space-y-1.5">
          {rows.map((r) => (
            <li key={r.asset.id}>
              <div className="flex justify-between text-sm">
                <span className="font-semibold">{r.asset.symbol}</span>
                {r.value === undefined ? <span className="text-xs text-warn">{r.error}</span> : <span className="dense">{num(r.value, 0)}% a year</span>}
              </div>
              {r.value !== undefined && <RangeBar low={r.low!} high={r.high!} value={r.value} lowLabel={`${num(r.low, 0)}% low of the year`} highLabel={`${num(r.high, 0)}% high`} />}
            </li>
          ))}
        </ul>
      )}
    </Load>
  );
}

function Sentiment() {
  const q = useSentiment();
  return (
    <Load query={q}>
      {({ value: s, provenance }) => (
        <div>
          <p className="flex items-baseline gap-2">
            <span className="dense text-2xl font-semibold">{s.value}</span>
            <span className="text-md">{s.label}</span>
          </p>
          <p className="text-xs text-soft">Crypto fear and greed index. 0 is extreme fear, 100 is extreme greed.</p>
          <RangeBar low={0} high={100} value={s.value} lowLabel="Fear" highLabel="Greed" />
          <SentimentHistory points={s.history} />
          <Freshness of={provenance} className="mt-1" />
        </div>
      )}
    </Load>
  );
}
function SentimentHistory({ points }: { points: { ts: number; value: number; label: string }[] }) {
  if (points.length < 2) return null;
  const w = 100 / points.length;
  return (
    <figure className="mt-2">
      <div className="flex h-12 items-end gap-0.5" role="img" aria-label={`Last ${points.length} days, from ${points[0]!.value} to ${points.at(-1)!.value}`}>
        {points.map((p) => (
          <span key={p.ts} title={`${date(p.ts)}: ${p.value}, ${p.label}`} className="rounded-t-sm bg-edge last:bg-brass hover:bg-soft" style={{ width: `${w}%`, height: `${Math.max(p.value, 3)}%` }} />
        ))}
      </div>
      <figcaption className="dense flex justify-between text-2xs text-faint">
        <span>{date(points[0]!.ts)}</span>
        <span>{date(points.at(-1)!.ts)}</span>
      </figcaption>
    </figure>
  );
}

function AlertsWidget() {
  const q = useAlerts();
  const now = useNow();
  return (
    <Load query={q}>
      {(d) =>
        d.events.length ? (
          <ul>
            {d.events.slice(0, 5).map((e) => (
              <li key={e.id} className="border-b border-line py-1.5 text-sm last:border-0">
                <Link to={e.link} className={e.read ? 'hover:text-brass' : 'font-semibold hover:text-brass'}>
                  {e.title}
                </Link>
                <p className="truncate text-xs text-soft">
                  {ago(e.ts, now)}. {e.body}
                </p>
              </li>
            ))}
          </ul>
        ) : (
          <Empty title="No alerts have fired" action={<More to="/watchlists#alerts">{d.alerts.length ? `${d.alerts.length} active` : 'Create an alert'}</More>}>
            Watch a price, a move, volume, news or the scanner.
          </Empty>
        )
      }
    </Load>
  );
}

function NewsWidget({ wide }: { wide: boolean }) {
  const q = useNews({});
  const phone = usePhone();
  return (
    <Load query={q}>
      {(d) => {
        const rank = { high: 0, medium: 1, low: 2 };
        const top = [...d.stories].sort((a, b) => rank[a.relevance.level] - rank[b.relevance.level]).slice(0, phone ? 5 : wide ? 8 : 5);
        return top.length ? (
          <div className={wide ? 'gap-x-8 lg:columns-2 [&>*]:break-inside-avoid' : ''}>
            {top.map((s) => (
              <StoryLine key={s.id} story={s} />
            ))}
          </div>
        ) : (
          <Empty title="No stories yet">The feeds are read every ten minutes.</Empty>
        );
      }}
    </Load>
  );
}

function Favourites() {
  const lists = useWatchlists();
  const items = lists.data?.find((l) => l.is_favorites)?.items ?? [];
  const quotes = useQuotes(items.map((i) => i.asset_id));
  return (
    <Load query={lists}>
      {() =>
        items.length ? (
          <ul>
            {items.slice(0, 8).map((i) => (
              <QuoteLine key={i.asset_id} id={i.asset_id} symbol={i.symbol} name={i.name} {...quoteProps(quotes.data?.[i.asset_id])} />
            ))}
          </ul>
        ) : (
          <Empty title="No favourites yet">Press the star next to any asset to keep it here.</Empty>
        )
      }
    </Load>
  );
}

function Positions() {
  const q = usePortfolio();
  return (
    <Load query={q}>
      {(p) =>
        p.positions.length ? (
          <ul>
            {[...p.positions]
              .sort((a, b) => b.value - a.value)
              .slice(0, 8)
              .map((x) => (
                <QuoteLine key={x.asset_id} id={x.asset_id} symbol={x.symbol} name="" price={x.value} change={x.unrealized_pct} />
              ))}
          </ul>
        ) : (
          <Empty title="No open positions" action={<More to="/paper">Open paper trading</More>}>
            Search for an asset and choose the wallet icon to buy it with virtual money.
          </Empty>
        )
      }
    </Load>
  );
}

function Leaders() {
  const q = useCrypto();
  return (
    <Load query={q}>
      {(d) => (
        <>
          <ul>
            {d.rows.slice(0, 7).map((c) => (
              <QuoteLine key={c.asset_id} id={c.asset_id} symbol={c.symbol} name={c.name} image={c.image} price={c.price} change={c.change_24h} sparkline={c.sparkline} />
            ))}
          </ul>
          <Freshness of={d.provenance} className="mt-1.5" />
        </>
      )}
    </Load>
  );
}

const PAIRS = ['crypto:bitcoin', 'crypto:ethereum', 'crypto:solana', 'etf:SPY', 'etf:QQQ', 'etf:GLD'];
function Correlation() {
  const q = useCorrelation(PAIRS, 90);
  if (q.error && !q.data) return <Failure error={q.error} />;
  return <Load query={q}>{(d) => <CorrelationTable {...d} />}</Load>;
}

export const WIDGETS: Record<string, Widget> = {
  portfolio: { title: 'Paper portfolio', to: '/paper', size: 'l', body: () => <Portfolio /> },
  bitcoin: { title: 'Bitcoin', size: 's', body: () => <Coin id="crypto:bitcoin" /> },
  ethereum: { title: 'Ethereum', size: 's', body: () => <Coin id="crypto:ethereum" /> },
  'crypto-overview': { title: 'Crypto market', to: '/crypto', size: 's', body: () => <CryptoOverview /> },
  'stock-overview': { title: 'Stock indices', to: '/stocks', size: 's', body: () => <StockOverview /> },
  'crypto-movers': { title: 'Crypto gainers and losers', to: '/crypto', size: 'm', body: (s) => <Movers kind="crypto" wide={s !== 's'} /> },
  'stock-movers': { title: 'Stock gainers and losers', to: '/stocks', size: 'm', body: (s) => <Movers kind="stock" wide={s !== 's'} /> },
  scanner: { title: 'Scanner highlights', to: '/scanner', size: 'm', body: () => <ScanWidget /> },
  news: { title: 'Important news', to: '/news', size: 'm', body: (s) => <NewsWidget wide={s === 'l'} /> },
  favourites: { title: 'Favourites', to: '/watchlists', size: 's', body: () => <Favourites /> },
  positions: { title: 'Open positions', to: '/paper', size: 's', body: () => <Positions /> },
  sentiment: { title: 'Market sentiment', size: 's', body: () => <Sentiment /> },
  volatility: { title: 'Volatility', size: 's', body: () => <Volatility /> },
  trending: { title: 'Trending coins', to: '/crypto', size: 's', body: () => <Trending /> },
  volume: { title: 'Unusual volume', to: '/scanner', size: 'm', body: () => <ScanWidget only="volume" /> },
  alerts: { title: 'Alerts', to: '/watchlists#alerts', size: 's', body: () => <AlertsWidget /> },
  leaders: { title: 'Largest coins', to: '/crypto', size: 's', body: () => <Leaders /> },
  correlation: { title: 'Correlation, 90 days', size: 'm', body: () => <Correlation /> },
};
const HIDDEN = new Set(['leaders']);
const PHONE_FIRST = ['portfolio', 'bitcoin', 'ethereum', 'favourites', 'positions', 'alerts', 'crypto-movers', 'news', 'scanner', 'crypto-overview', 'stock-overview', 'sentiment'];

export function defaults(phone: boolean): WidgetState[] {
  const ids = Object.keys(WIDGETS);
  const order = phone ? [...PHONE_FIRST, ...ids.filter((i) => !PHONE_FIRST.includes(i))] : ids;
  return order.map((id) => ({ id, size: phone && (id === 'bitcoin' || id === 'ethereum') ? 's' : WIDGETS[id]!.size, visible: !HIDDEN.has(id) && !(phone && ['volatility', 'correlation', 'volume', 'trending', 'stock-movers'].includes(id)) }));
}

/** Saved layouts survive updates: unknown widgets are dropped and new ones are appended. */
export function merge(saved: WidgetState[] | undefined, phone: boolean): WidgetState[] {
  const all = defaults(phone);
  if (!saved) return all;
  const known = saved.filter((w, i) => WIDGETS[w.id] && saved.findIndex((x) => x.id === w.id) === i);
  return [...known, ...all.filter((w) => !known.some((k) => k.id === w.id))];
}
