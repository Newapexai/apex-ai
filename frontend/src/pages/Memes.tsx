import { Search } from 'lucide-react';
import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { api, enc } from '@/api/client';
import { useMemes } from '@/api/hooks';
import type { Meme } from '@/api/types';
import { assetPath, TradeButton, StarButton } from '@/components/assets';
import { AssetIcon, Change, Empty, Failure, Freshness, Load, Notice, Page, Panel, Price } from '@/components/data';
import { MarketTabs } from '@/components/MarketTabs';
import { MemeRisk, network, RISK_TONE, RISK_WORD } from '@/components/MemeRisk';
import { Table, type Column } from '@/components/Table';
import { Button, cx, Dialog } from '@/components/ui';
import { big, num, span } from '@/lib/format';
import { useNow } from '@/lib/ui-settings';

const age = (m: Meme, now: number) => (m.pair.created_at ? span(now - m.pair.created_at) : '–');

function Name({ m, stacked }: { m: Meme; stacked?: boolean }) {
  return (
    <span className="flex min-w-0 items-center gap-2">
      <AssetIcon symbol={m.pair.base_symbol} image={m.pair.image} size={stacked ? 26 : 18} />
      <Link to={assetPath(m.pair.key)} className="cell-link min-w-0 truncate hover:text-brass">
        <span className="font-semibold">{m.pair.base_symbol}</span> <span className="text-soft">{m.pair.base_name}</span>
      </Link>
    </span>
  );
}
/* The same signal can come from the last hour and the last day; its name is enough once. */
function Signals({ m }: { m: Meme }) {
  const text = [...new Set(m.signals.map((s) => s.label))].join(', ');
  return (
    <span className="block w-52 truncate text-soft" title={m.signals.map((s) => `${s.label}: ${s.evidence}`).join('\n')}>
      {text || '–'}
    </span>
  );
}
function Risk({ m, onOpen }: { m: Meme; onOpen: (m: Meme) => void }) {
  return (
    <button type="button" onClick={() => onOpen(m)} className={cx('relative z-10 underline decoration-dotted underline-offset-3', RISK_TONE[m.risk_level])} aria-label={`${RISK_WORD[m.risk_level]} ${m.risk} of 100 risk points, show reasons`}>
      {RISK_WORD[m.risk_level]} {m.risk}
    </button>
  );
}

export default function Memes() {
  const q = useMemes();
  const now = useNow();
  const [open, setOpen] = useState<Meme | null>(null);
  const [text, setText] = useState('');
  const [asked, setAsked] = useState('');
  const found = useQuery<Meme[], Error>({ queryKey: ['memes', 'search', asked], queryFn: () => api(`memes/search?q=${enc(asked)}`), enabled: asked.length > 1 });

  const columns: Column<Meme>[] = [
    { key: 'star', label: '', left: true, render: (m) => <StarButton id={m.pair.key} symbol={m.pair.base_symbol} className="-ml-2" /> },
    { key: 'name', label: 'Token', left: true, sort: (m) => m.pair.base_symbol, render: (m) => <Name m={m} /> },
    { key: 'risk', label: 'Risk', left: true, sort: (m) => -m.risk, render: (m) => <Risk m={m} onOpen={setOpen} /> },
    { key: 'signals', label: 'Signals', left: true, from: 'lg', render: (m) => <Signals m={m} /> },
    { key: 'activity', label: 'Activity', title: 'How unusual trading is, from 0 to 100. Not a rating.', sort: (m) => m.activity, render: (m) => num(m.activity, 0) },
    { key: 'price', label: 'Price', sort: (m) => m.pair.price, render: (m) => <Price value={m.pair.price} /> },
    { key: 'h1', label: '1 h', sort: (m) => m.pair.change_1h, render: (m) => <Change value={m.pair.change_1h} digits={1} />, from: 'lg' },
    { key: 'h24', label: '24 h', sort: (m) => m.pair.change_24h, render: (m) => <Change value={m.pair.change_24h} digits={1} /> },
    { key: 'liquidity', label: 'Liquidity', sort: (m) => m.pair.liquidity, render: (m) => big(m.pair.liquidity) },
    { key: 'volume', label: 'Volume 24 h', sort: (m) => m.pair.volume_24h, render: (m) => big(m.pair.volume_24h) },
    { key: 'cap', label: 'Market value', sort: (m) => m.pair.market_cap ?? m.pair.fdv, render: (m) => big(m.pair.market_cap ?? m.pair.fdv), from: 'xl' },
    { key: 'trades', label: 'Buys / sells', title: 'Number of trades in 24 hours', render: (m) => `${big(m.pair.buys_24h, '')} / ${big(m.pair.sells_24h, '')}`, from: 'xl' },
    { key: 'age', label: 'Age', sort: (m) => m.pair.created_at, render: (m) => age(m, now) },
    { key: 'net', label: 'Network', left: true, sort: (m) => network(m.pair.network), render: (m) => <span className="text-soft">{network(m.pair.network)}</span>, from: 'xl' },
    { key: 'trade', label: '', render: (m) => <TradeButton id={m.pair.key} symbol={m.pair.base_symbol} />, from: 'lg' },
  ];
  const mobile = (m: Meme) => (
    <div className="dense flex items-start gap-2">
      <div className="min-w-0 flex-1">
        <Name m={m} stacked />
        <p className="mt-0.5 flex flex-wrap gap-x-3 text-xs text-soft">
          <Risk m={m} onOpen={setOpen} />
          <span>Liquidity {big(m.pair.liquidity)}</span>
          <span>{age(m, now)} old</span>
        </p>
      </div>
      <div className="text-right">
        <Price value={m.pair.price} className="block" />
        <Change value={m.pair.change_24h} digits={1} className="text-xs" />
      </div>
    </div>
  );
  const table = (rows: Meme[]) => <Table label="Meme coins" rows={rows} columns={columns} rowKey={(m) => m.pair.key} initial={{ key: 'activity', down: true }} mobile={mobile} />;

  return (
    <Page
      title="Meme coins"
      intro="New and active tokens on decentralised exchanges, with the warning signs found in their trading data."
      wideActions
      actions={
        <form className="flex w-full gap-2" onSubmit={(e) => (e.preventDefault(), setAsked(text.trim()))}>
          <input aria-label="Token name or address" className="field w-56 max-md:w-auto max-md:flex-1" placeholder="Name or token address" value={text} onChange={(e) => (setText(e.target.value), !e.target.value && setAsked(''))} />
          <Button type="submit" icon={<Search size={14} />} busy={found.isFetching}>
            Look up
          </Button>
        </form>
      }
    >
      <MarketTabs />
      <Notice tone="warn">Most new tokens lose nearly all their value, and many are built to do so. This page finds warning signs. It cannot prove that a token is safe, because the contract code is not checked.</Notice>
      {asked && (
        <Panel flush title={`Results for “${asked}”`} className="mt-3">
          {found.data ? found.data.length ? table(found.data) : <p className="px-(--pad) pb-3 text-sm text-soft">No pool found.</p> : found.error ? <div className="px-(--pad)"><Failure error={found.error} /></div> : <p className="px-(--pad) pb-3 text-sm text-soft">Searching…</p>}
        </Panel>
      )}
      <Panel
        flush
        className="mt-3"
        title="Discovered now"
        aside={<Freshness of={q.data?.sources.find((s) => s.provenance)?.provenance} />}
        footer="Activity describes trading, not quality. Paid promotion on DexScreener lowers trust, so it raises the risk number."
      >
        <div className={q.data ? '' : 'px-(--pad)'}>
          <Load query={q} rows={10}>{(d) => (d.tokens.length ? table(d.tokens) : <div className="px-(--pad)"><Empty title="Nothing found">The sources list no active token with enough liquidity right now.</Empty></div>)}</Load>
        </div>
      </Panel>
      {q.data?.sources.some((s) => s.error) && <p className="mt-2 text-xs text-warn">Missing: {q.data.sources.filter((s) => s.error).map((s) => `${s.name} (${s.error})`).join('; ')}</p>}
      {open && (
        <Dialog title={`${open.pair.base_symbol} · ${open.pair.base_name}`} onClose={() => setOpen(null)}>
          <MemeRisk meme={open} />
        </Dialog>
      )}
    </Page>
  );
}
