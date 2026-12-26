import { useMemo, useState } from 'react';
import { useEtfs, useIndices, useStocks } from '@/api/hooks';
import type { Stock } from '@/api/types';
import { AssetName, assetPath, StarButton, TradeButton } from '@/components/assets';
import { Change, Freshness, Load, Page, Panel, Price } from '@/components/data';
import { MarketTabs } from '@/components/MarketTabs';
import { Sparkline } from '@/components/Sparkline';
import { Table, type Column } from '@/components/Table';
import { Segmented } from '@/components/ui';
import { closedWhy, big, dateTime, time, until } from '@/lib/format';
import { useNow } from '@/lib/ui-settings';
import { Link } from 'react-router-dom';

const star: Column<Stock> = { key: 'star', label: '', left: true, render: (c) => <StarButton id={c.asset_id} symbol={c.symbol} className="-ml-2" /> };
const base: Column<Stock>[] = [
  { key: 'name', label: 'Name', left: true, sort: (s) => s.symbol, render: (s) => <AssetName id={s.asset_id} symbol={s.symbol} name={s.name} /> },
  { key: 'price', label: 'Price', sort: (s) => s.price, render: (s) => <Price value={s.price} /> },
  { key: 'change', label: 'Change', sort: (s) => s.change_pct, render: (s) => <Change value={s.change_pct} /> },
];
const stockColumns: Column<Stock>[] = [
  star,
  ...base,
  { key: 'volume', label: 'Shares', title: 'Shares traded in the newest session', sort: (s) => s.volume, render: (s) => big(s.volume, '') },
  { key: 'traded', label: 'Traded value', title: 'Shares times price in the newest session', sort: (s) => s.traded, render: (s) => big(s.traded) },
  { key: 'sector', label: 'Sector', left: true, sort: (s) => s.sector ?? '', render: (s) => <span className="text-soft">{s.sector ?? '–'}</span>, from: 'lg' },
  { key: 'trade', label: '', render: (s) => <TradeButton id={s.asset_id} symbol={s.symbol} />, from: 'lg' },
];
const etfColumns: Column<Stock>[] = [star, ...base, { key: 'spark', label: 'Session', render: (s) => <Sparkline data={s.sparkline} change={s.change_pct} />, from: 'md' }, { key: 'trade', label: '', render: (s) => <TradeButton id={s.asset_id} symbol={s.symbol} />, from: 'lg' }];

const line = (s: Stock) => (
  <div className="flex items-center gap-2">
    <div className="dense min-w-0 flex-1">
      <AssetName id={s.asset_id} symbol={s.symbol} name={s.name} stacked />
    </div>
    <div className="dense w-24 text-right">
      <Price value={s.price} className="block" />
      <Change value={s.change_pct} className="text-xs" />
    </div>
    <StarButton id={s.asset_id} symbol={s.symbol} className="-mr-3" />
  </div>
);

function Indices() {
  const q = useIndices();
  return (
    <Load query={q} rows={2}>
      {(d) => (
        <ul className="mb-3 grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-line bg-line md:grid-cols-5">
          {d.rows.map((r) => (
            <li key={r.symbol} className="relative bg-panel p-(--pad) last:max-md:col-span-2 hover:bg-hover">
              <Link to={assetPath(r.asset_id)} className="cell-link text-xs text-soft">
                {r.name}
              </Link>
              <p className="dense flex items-baseline justify-between gap-2">
                <span className="text-md font-semibold">{r.price.toLocaleString('en-US', { maximumFractionDigits: 2, minimumFractionDigits: 2 })}</span>
                <Change value={r.change_pct} className="text-sm" />
              </p>
              <Sparkline data={r.sparkline} change={r.change_pct} height={26} className="mt-1 h-6 w-full" />
            </li>
          ))}
        </ul>
      )}
    </Load>
  );
}

export default function Stocks() {
  const [view, setView] = useState<'stocks' | 'etfs'>('stocks');
  const [sector, setSector] = useState('');
  const stocks = useStocks();
  const etfs = useEtfs();
  const now = useNow();
  const q = view === 'stocks' ? stocks : etfs;
  const market = stocks.data?.market ?? etfs.data?.market;
  const sectors = useMemo(() => [...new Set((stocks.data?.rows ?? []).map((r) => r.sector).filter(Boolean) as string[])].sort(), [stocks.data]);
  const rows = useMemo(() => (stocks.data?.rows ?? []).filter((r) => !sector || r.sector === sector), [stocks.data, sector]);
  return (
    <Page
      title="Stocks"
      intro={
        market &&
        (market.open
          ? `The US market is open and closes at ${time(market.closes_at)}. Free sources are delayed by up to 15 minutes.`
          : `The US market is closed (${closedWhy(market.reason)}). It opens ${until(market.next_open, now)}, on ${dateTime(market.next_open)}. Prices are from the last session.`)
      }
    >
      <MarketTabs />
      <Indices />
      <Panel
        flush
        title={view === 'stocks' ? 'US stocks' : 'Exchange-traded funds'}
        aside={
          <span className="flex flex-wrap items-center gap-2">
            <Freshness of={q.data?.provenance} />
            {view === 'stocks' && sectors.length > 0 && (
              <select aria-label="Sector" className="field w-40" value={sector} onChange={(e) => setSector(e.target.value)}>
                <option value="">All sectors</option>
                {sectors.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            )}
            <Segmented label="Table" value={view} onChange={setView} options={[['stocks', 'Stocks'], ['etfs', 'ETFs']]} />
          </span>
        }
      >
        <div className={q.data ? '' : 'px-(--pad)'}>
          {view === 'stocks' ? (
            <Load query={stocks} rows={12}>
              {() => <Table label="US stocks" rows={rows} columns={stockColumns} rowKey={(r) => r.asset_id} initial={{ key: 'traded', down: true }} mobile={line} />}
            </Load>
          ) : (
            <Load query={etfs} rows={12}>
              {(d) => <Table label="ETFs" rows={d.rows} columns={etfColumns} rowKey={(r) => r.asset_id} mobile={line} />}
            </Load>
          )}
        </div>
      </Panel>
    </Page>
  );
}
