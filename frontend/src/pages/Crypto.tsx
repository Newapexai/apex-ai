import { useMemo, useState } from 'react';
import { useCrypto, useGlobal, useSentiment } from '@/api/hooks';
import type { Coin } from '@/api/types';
import { AssetName, StarButton, TradeButton } from '@/components/assets';
import { Change, Freshness, Load, Page, Panel, Price, Stat } from '@/components/data';
import { MarketTabs } from '@/components/MarketTabs';
import { Sparkline } from '@/components/Sparkline';
import { Table, type Column } from '@/components/Table';
import { Segmented } from '@/components/ui';
import { big, pct } from '@/lib/format';

const columns: Column<Coin>[] = [
  { key: 'star', label: '', left: true, render: (c) => <StarButton id={c.asset_id} symbol={c.symbol} className="-ml-2" /> },
  { key: 'rank', label: 'Rank', sort: (c) => c.rank, render: (c) => <span className="text-faint">{c.rank ?? '–'}</span>, from: 'md' },
  { key: 'name', label: 'Coin', left: true, sort: (c) => c.name, render: (c) => <AssetName id={c.asset_id} symbol={c.symbol} name={c.name} image={c.image} /> },
  { key: 'price', label: 'Price', sort: (c) => c.price, render: (c) => <Price value={c.price} /> },
  { key: 'h1', label: '1 h', sort: (c) => c.change_1h, render: (c) => <Change value={c.change_1h} />, from: 'lg' },
  { key: 'h24', label: '24 h', sort: (c) => c.change_24h, render: (c) => <Change value={c.change_24h} /> },
  { key: 'd7', label: '7 d', sort: (c) => c.change_7d, render: (c) => <Change value={c.change_7d} /> },
  { key: 'd30', label: '30 d', sort: (c) => c.change_30d, render: (c) => <Change value={c.change_30d} />, from: 'xl' },
  { key: 'volume', label: 'Volume 24 h', sort: (c) => c.volume_24h, render: (c) => big(c.volume_24h) },
  { key: 'cap', label: 'Market value', sort: (c) => c.market_cap, render: (c) => big(c.market_cap) },
  { key: 'fdv', label: 'Fully diluted', title: 'Price times the total supply that can ever exist', sort: (c) => c.fdv, render: (c) => big(c.fdv), from: 'xl' },
  { key: 'supply', label: 'Circulating', sort: (c) => c.circulating, render: (c) => big(c.circulating, ''), from: 'xl' },
  { key: 'spark', label: '7 days', render: (c) => <Sparkline data={c.sparkline} width={90} height={22} />, from: 'lg' },
  { key: 'trade', label: '', render: (c) => <TradeButton id={c.asset_id} symbol={c.symbol} />, from: 'lg' },
];

export default function Crypto() {
  const table = useCrypto();
  const global = useGlobal();
  const mood = useSentiment();
  const [view, setView] = useState<'all' | 'memes'>('all');
  const rows = useMemo(() => (table.data?.rows ?? []).filter((r) => view === 'all' || r.meme), [table.data, view]);
  return (
    <Page title="Crypto" intro="Prices from Binance where it lists the coin, everything else from the market table. Select a coin for charts and analysis.">
      <MarketTabs />
      {global.data && (
        <dl className="mb-3 flex flex-wrap gap-x-10 gap-y-2 max-md:grid max-md:grid-cols-2">
          <Stat label="Total market value" note={<Change value={global.data.value.market_cap_change_24h} />}>
            {big(global.data.value.market_cap)}
          </Stat>
          <Stat label="Traded in 24 h">{big(global.data.value.volume_24h)}</Stat>
          <Stat label="Bitcoin share">{pct(global.data.value.btc_dominance, false, 1)}</Stat>
          {mood.data && (
            <Stat label="Fear and greed" note={mood.data.value.label}>
              {mood.data.value.value}
            </Stat>
          )}
        </dl>
      )}
      <Panel
        flush
        title="Market table"
        aside={
          <span className="flex items-center gap-3">
            <Freshness of={table.data?.provenance} />
            <Segmented label="Coins shown" value={view} onChange={setView} options={[['all', 'All'], ['memes', 'Established memes']]} />
          </span>
        }
      >
        <div className={table.data ? '' : 'px-(--pad)'}>
          <Load query={table} rows={12}>
            {() => (
              <Table
                label="Crypto market"
                rows={rows}
                columns={rows.some((c) => c.sparkline.length > 1) ? columns : columns.filter((c) => c.key !== 'spark')}
                rowKey={(c) => c.asset_id}
                initial={{ key: 'cap', down: true }}
                mobile={(c) => (
                  <div className="flex items-center gap-2">
                    <div className="dense min-w-0 flex-1">
                      <AssetName id={c.asset_id} symbol={c.symbol} name={c.name} image={c.image} stacked />
                    </div>
                    <Sparkline data={c.sparkline} width={56} height={24} />
                    <div className="dense w-24 text-right">
                      <Price value={c.price} className="block" />
                      <Change value={c.change_24h} className="text-xs" />
                    </div>
                    <StarButton id={c.asset_id} symbol={c.symbol} className="-mr-3" />
                  </div>
                )}
              />
            )}
          </Load>
        </div>
      </Panel>
    </Page>
  );
}
