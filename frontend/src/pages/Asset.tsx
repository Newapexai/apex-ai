import { Bell, MessageSquareText, Wallet } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useAnalysis, useAsset, useCandles, useCoinDetail, useMeme, useNews, usePortfolio, useStatus } from '@/api/hooks';
import type { AssetInfo, Candles, Factor, Interval, Scan, Snapshot } from '@/api/types';
import { useAnalyst } from '@/components/Analyst';
import { StarButton, useAssetActions } from '@/components/assets';
import { OVERLAYS, PriceChart, type Overlay } from '@/components/charts';
import { AssetIcon, Change, Empty, Failure, Freshness, kindLabel, kindOf, Line, Load, Loading, Page, Panel, Price } from '@/components/data';
import { StoryLine } from '@/components/feeds';
import { MemeRisk } from '@/components/MemeRisk';
import { RiskReward } from '@/components/RiskReward';
import { Button, cx, Segmented } from '@/components/ui';
import { closedWhy, big, dateTime, money, num, pct, price, quantity, utcDate } from '@/lib/format';
import { usePhone, useUi } from '@/lib/ui-settings';

const INTERVALS: [Interval, string][] = [['5m', '5 min'], ['15m', '15 min'], ['1h', '1 h'], ['4h', '4 h'], ['1d', '1 day'], ['1w', '1 week']];
const stored = (): Overlay[] => {
  try {
    const v = JSON.parse(localStorage.getItem('apex-overlays') ?? '') as string[];
    return v.filter((k): k is Overlay => k in OVERLAYS);
  } catch {
    return ['volume', 'ema'];
  }
};

/** The data that comes with the phone edition has no bars below one hour, and stocks always come from there. */
const useIntervals = (id: string) => {
  const phone = useStatus().data?.phone;
  return phone && !(phone.live && /^(crypto|dex):/.test(id)) ? INTERVALS.filter(([i]) => i !== '5m' && i !== '15m') : INTERVALS;
};

export default function AssetPage() {
  const id = decodeURIComponent(useParams().id ?? '');
  const info = useAsset(id);
  const { setContext } = useAnalyst();
  const asset = info.data?.asset;
  useEffect(() => {
    if (asset) setContext(asset);
    return () => setContext(null);
  }, [asset?.id, setContext]); // eslint-disable-line react-hooks/exhaustive-deps
  if (info.error && !info.data)
    return (
      <Page title={id.split(':').pop() ?? 'Asset'}>
        <Failure error={info.error} retry={() => void info.refetch()} />
      </Page>
    );
  if (!info.data) return <Loading className="p-6" />;
  return <Loaded key={id} id={id} info={info.data} />;
}

function Loaded({ id, info }: { id: string; info: AssetInfo }) {
  const kind = kindOf(id);
  const { asset, quote, row, market } = info;
  const { trade, alert } = useAssetActions();
  const { ask } = useAnalyst();
  const { ui, change } = useUi();
  const phone = usePhone();
  const go = useNavigate();
  const [interval, setInterval] = useState<Interval>(kind === 'dex' ? '1h' : '1d');
  const candles = useCandles(id, interval);
  const analysis = useAnalysis(id, interval);
  const position = usePortfolio().data?.positions.find((p) => p.asset_id === id);
  const symbol = asset.symbol.replace(/^\^/, '');

  return (
    <div className="mx-auto max-w-[110rem] p-3 md:p-4">
      <title>{`${symbol} ${price(quote.price, kind === 'index' ? '' : '$')} · APEX AI`}</title>
      <header className="mb-3 flex flex-wrap items-center gap-x-6 gap-y-3">
        <div className="flex min-w-0 items-center gap-3">
          <AssetIcon symbol={asset.symbol} image={asset.image ?? row?.image} size={36} />
          <div className="min-w-0">
            <h1 className="wide truncate text-xl">
              {asset.name} <span className="font-normal text-soft">{asset.name !== symbol && symbol}</span>
            </h1>
            <p className="text-xs text-soft">
              {kindLabel(id)}
              {row?.rank && `, rank ${row.rank}`}
              {row?.sector && `, ${row.sector}`}
              {market && !market.open && `, market closed: ${closedWhy(market.reason)}`}
            </p>
          </div>
          <StarButton id={id} symbol={symbol} />
        </div>
        <div>
          <p className="dense flex items-baseline gap-3">
            <Price value={quote.price} points={kind === 'index'} className="text-2xl font-semibold" />
            <Change value={quote.change_pct} arrow className="text-md" />
          </p>
          <Freshness of={quote.provenance} />
        </div>
        <div className="flex flex-wrap gap-2 max-md:w-full md:ml-auto [&>*]:max-md:flex-1">
          {kind !== 'index' && (
            <Button tone="primary" icon={<Wallet size={15} />} onClick={() => trade(id)}>
              Paper trade
            </Button>
          )}
          <Button icon={<Bell size={15} />} onClick={() => alert(asset, quote.price)}>
            Alert
          </Button>
          <Button
            icon={<MessageSquareText size={15} />}
            onClick={() => {
              if (phone) go('/analyst');
              else if (!ui.analyst_open) change({ analyst_open: true });
              ask(`Tell me about ${asset.name}`);
            }}
          >
            Analyse
          </Button>
        </div>
      </header>

      <div className="grid gap-3 xl:grid-cols-[minmax(0,1fr)_21rem]">
        <div className="min-w-0 space-y-3">
          <ChartPanel id={id} candles={candles} interval={interval} setInterval={setInterval} levels={analysis.data?.snapshot.levels} />
          <div className="grid gap-3 md:grid-cols-2">
            <Technicals query={analysis} interval={interval} />
            <Panel title="Why the scanner scores it" aside={analysis.data?.scan && <ScoreText scan={analysis.data.scan} />}>
              {analysis.data?.scan ? <Factors factors={analysis.data.scan.factors} /> : analysis.isPending ? <Loading /> : <Empty title="No score">{kind === 'index' ? 'Indices are not scanned.' : 'There is not enough daily history to score it.'}</Empty>}
            </Panel>
          </div>
          <NewsPanel id={id} name={asset.name} />
        </div>
        <aside className="space-y-3 max-xl:grid max-xl:gap-3 max-xl:space-y-0 max-xl:md:grid-cols-2">
          {position && (
            <Panel title="Your paper position">
              <dl>
                <Line label="Quantity">{quantity(position.quantity)}</Line>
                <Line label="Value">{money(position.value)}</Line>
                <Line label="Average cost">{price(position.average_cost)}</Line>
                <Line label="Open profit or loss">
                  {money(position.unrealized, true)} <Change value={position.unrealized_pct} />
                </Line>
              </dl>
              <Button className="mt-2 w-full" onClick={() => trade(id, 'sell')}>
                Sell
              </Button>
            </Panel>
          )}
          {kind === 'dex' ? <DexPanel id={id} /> : <MarketPanel info={info} />}
          <Panel title="Risk and reward">
            <RiskReward price={quote.price} snapshot={analysis.data?.snapshot} />
          </Panel>
          {kind === 'crypto' && <About id={id.split(':')[1]!} />}
        </aside>
      </div>
    </div>
  );
}

function ChartPanel({ id, candles, interval, setInterval, levels }: { id: string; candles: ReturnType<typeof useCandles>; interval: Interval; setInterval: (i: Interval) => void; levels?: Snapshot['levels'] }) {
  const [show, setShow] = useState<Overlay[]>(stored);
  const intervals = useIntervals(id);
  const [table, setTable] = useState(false);
  const toggle = (o: Overlay) => {
    const next = show.includes(o) ? show.filter((x) => x !== o) : [...show, o];
    setShow(next);
    try {
      localStorage.setItem('apex-overlays', JSON.stringify(next));
    } catch {
      /* the choice then lasts until the page closes */
    }
  };
  const panes = Number(show.includes('rsi')) + Number(show.includes('macd'));
  const height = ['h-72 md:h-[26rem]', 'h-96 md:h-[32rem]', 'h-[28rem] md:h-[38rem]'][panes]!;
  return (
    <Panel flush>
      <div className="flex flex-wrap items-center gap-2 border-b border-line px-(--pad) py-2">
        <Segmented label="Interval" value={interval} onChange={setInterval} options={intervals} />
        <div className="flex max-w-full gap-1 overflow-x-auto max-md:-mr-(--pad) max-md:flex-1 md:flex-wrap">
          {(Object.keys(OVERLAYS) as Overlay[]).map((o) => (
            <button
              key={o}
              type="button"
              aria-pressed={show.includes(o)}
              onClick={() => toggle(o)}
              className={cx('h-7 shrink-0 rounded-md px-2 text-xs whitespace-nowrap pointer-coarse:h-10', show.includes(o) ? 'bg-raised font-semibold' : 'text-soft hover:bg-hover hover:text-ink')}
            >
              {OVERLAYS[o].label}
            </button>
          ))}
        </div>
        <Freshness of={candles.data?.provenance} />
      </div>
      <div className="p-2">
        {candles.data ? (
          candles.data.candles.length > 1 ? (
            <PriceChart key={id} data={candles.data} interval={interval} show={show} levels={levels} height={height} />
          ) : (
            <Empty title="No history yet">The source has no bars for this interval. Try a longer one.</Empty>
          )
        ) : candles.error ? (
          <div className={cx(height, 'flex items-center px-2')}>
            <Failure error={candles.error} retry={() => void candles.refetch()} />
          </div>
        ) : (
          <div className={cx(height, 'skeleton')} />
        )}
      </div>
      {candles.data && (
        <div className="border-t border-line px-(--pad) py-1.5 text-xs">
          <button type="button" aria-expanded={table} onClick={() => setTable(!table)} className="text-soft hover:text-ink">
            {table ? 'Hide the table' : 'Show the last bars as a table'}
          </button>
          {show.includes('vwap') && <span className="ml-4 text-faint">VWAP: {candles.data.vwap_kind}</span>}
          {table && <BarTable data={candles.data} daily={interval === '1d' || interval === '1w'} />}
        </div>
      )}
    </Panel>
  );
}

function BarTable({ data, daily }: { data: Candles; daily: boolean }) {
  return (
    <div className="mt-2 max-h-72 overflow-auto">
      <table className="dense w-full text-right">
        <thead className="sticky top-0 bg-panel text-soft">
          <tr>
            <th className="text-left font-medium">Time</th>
            {['Open', 'High', 'Low', 'Close', 'Volume', 'RSI'].map((h) => (
              <th key={h} className="px-2 font-medium">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.candles
            .map((c, i) => ({ c, rsi: data.indicators.rsi?.[i] }))
            .slice(-60)
            .reverse()
            .map(({ c, rsi }) => (
              <tr key={c.ts} className="border-t border-line">
                <td className="py-0.5 text-left text-soft">
                  {daily ? utcDate(c.ts) : dateTime(c.ts)}
                  {!c.closed && ' (still open)'}
                </td>
                {[c.open, c.high, c.low, c.close].map((v, i) => (
                  <td key={i} className="px-2">
                    {price(v, '')}
                  </td>
                ))}
                <td className="px-2">{big(c.volume, '')}</td>
                <td className="px-2">{num(rsi, 1)}</td>
              </tr>
            ))}
        </tbody>
      </table>
    </div>
  );
}

function Technicals({ query, interval }: { query: ReturnType<typeof useAnalysis>; interval: Interval }) {
  return (
    <Panel title={`Calculations, ${INTERVALS.find((i) => i[0] === interval)![1]} bars`} aside={<Freshness of={query.data?.provenance} />}>
      <Load query={query} rows={8}>
        {({ snapshot: s }) => {
          const n = (k: string) => s[k] as number | null;
          if (s.bars < 2) return <Empty title="Not enough history" />;
          return (
            <>
              <p className="mb-1 text-sm">
                Condition: <strong>{s.regime.label}</strong>
              </p>
              <dl className="grid gap-x-6 sm:grid-cols-2 md:grid-cols-1 lg:grid-cols-2">
                <Line label="RSI 14" title="Above 70 is commonly read as a fast rise, below 30 as a fast fall">{num(n('rsi14'), 1)}</Line>
                <Line label="MACD histogram">{price(n('macd_hist'), '')}</Line>
                <Line label="EMA 20">{price(n('ema20'))}</Line>
                <Line label="EMA 50">{price(n('ema50'))}</Line>
                <Line label="SMA 200">{price(n('sma200'))}</Line>
                <Line label="VWAP, 20 bars">{price(n('vwap20'))}</Line>
                <Line label="Bollinger low">{price(n('bb_lower'))}</Line>
                <Line label="Bollinger high">{price(n('bb_upper'))}</Line>
                <Line label="Average range (ATR)">{pct(n('atr_pct'), false)}</Line>
                <Line label="Volume against average">{n('volume_ratio') === null ? '–' : `${num(n('volume_ratio'))}×`}</Line>
                <Line label="Volatility, a year">{pct(n('volatility'), false, 1)}</Line>
                <Line label="Largest fall">{pct(n('max_drawdown'), true, 1)}</Line>
                <Line label="Sharpe ratio">{num(n('sharpe'))}</Line>
                <Line label="Sortino ratio">{num(n('sortino'))}</Line>
              </dl>
              <h3 className="mt-3 text-xs text-soft">Support and resistance estimates</h3>
              <dl>
                {[...s.levels.resistance].reverse().map((l) => (
                  <Level key={`r${l.price}`} side="Resistance" {...l} />
                ))}
                {s.levels.support.map((l) => (
                  <Level key={`s${l.price}`} side="Support" {...l} />
                ))}
              </dl>
              {!s.levels.support.length && !s.levels.resistance.length && <p className="text-sm text-soft">No level was touched more than once.</p>}
              <p className="mt-2 text-2xs text-faint">
                {s.bars} closed bars, last from {interval === '1d' || interval === '1w' ? utcDate(s.bar_ts) : dateTime(s.bar_ts)}. Levels are areas where price turned before, not promises.
              </p>
            </>
          );
        }}
      </Load>
    </Panel>
  );
}
const Level = ({ side, price: p, touches, distance_pct }: { side: string; price: number; touches: number; distance_pct: number }) => (
  <Line label={`${side}, ${touches} touches`}>
    {price(p)} <span className="text-soft">{pct(distance_pct, true, 1)}</span>
  </Line>
);

function ScoreText({ scan }: { scan: Scan }) {
  return (
    <span className="dense text-sm">
      <strong>{scan.score.toFixed(0)}</strong> <span className="text-soft">of {scan.max_score.toFixed(0)}, {scan.direction}</span>
    </span>
  );
}

export function Factors({ factors }: { factors: Factor[] }) {
  return (
    <ul>
      {factors.map((f) => (
        <li key={f.key} className="border-b border-line py-1.5 last:border-0">
          <div className="flex justify-between gap-3 text-sm">
            <span className={cx(!f.points && 'text-soft')}>{f.label}</span>
            <span className="dense whitespace-nowrap">
              {f.available ? f.points.toFixed(1) : 'no data'} <span className="text-faint">of {f.weight.toFixed(0)}</span>
            </span>
          </div>
          <p className="text-xs text-soft">{f.text}</p>
        </li>
      ))}
    </ul>
  );
}

function MarketPanel({ info: { row, quote } }: { info: AssetInfo }) {
  if (!row)
    return (
      <Panel title="Market data">
        <dl>
          <Line label="Volume">{big(quote.volume_24h, '')}</Line>
        </dl>
        <p className="mt-2 text-xs text-faint">Free sources give no size or supply figures for this instrument.</p>
      </Panel>
    );
  const coin = row.id !== undefined;
  return (
    <Panel title="Market data">
      <dl>
        {coin ? (
          <>
            <Line label="Market value">{big(row.market_cap)}</Line>
            <Line label="Fully diluted value">{big(row.fdv)}</Line>
            <Line label="Traded in 24 h">{big(row.volume_24h)}</Line>
            <Line label="Traded against market value">{row.market_cap && row.volume_24h ? pct((row.volume_24h / row.market_cap) * 100, false, 1) : '–'}</Line>
            <Line label="24 h range">
              {row.low_24h && row.high_24h ? `${price(row.low_24h)} to ${price(row.high_24h)}` : '–'}
            </Line>
            <Line label="7 days">
              <Change value={row.change_7d} />
            </Line>
            <Line label="30 days">
              <Change value={row.change_30d} />
            </Line>
            <Line label="Highest ever">
              {price(row.ath)} <Change value={row.ath_change} digits={0} />
            </Line>
            <Line label="Circulating supply">{big(row.circulating, '')}</Line>
            <Line label="Total supply">{big(row.total_supply, '')}</Line>
            <Line label="Maximum supply">{row.max_supply ? big(row.max_supply, '') : 'no limit known'}</Line>
          </>
        ) : (
          <>
            <Line label="Shares traded">{big(row.volume, '')}</Line>
            <Line label="Traded value">{big(row.traded)}</Line>
            <Line label="Change">{money(row.change, true)}</Line>
            <Line label="Sector">{row.sector ?? '–'}</Line>
          </>
        )}
      </dl>
    </Panel>
  );
}

function DexPanel({ id }: { id: string }) {
  const q = useMeme(id);
  return (
    <Panel title="Token risk" className="max-xl:md:row-span-2">
      <Load query={q} rows={8}>{(m) => <MemeRisk meme={m} />}</Load>
    </Panel>
  );
}

function About({ id }: { id: string }) {
  const q = useCoinDetail(id, true);
  return (
    <Panel title="Project and exchanges" aside={<Freshness of={q.data?.provenance} />}>
      <Load query={q}>
        {({ value: d }) => (
          <>
            {d.description && <p className="mb-2 line-clamp-6 text-sm text-soft">{d.description}</p>}
            <dl>
              {d.genesis_date && <Line label="First block">{d.genesis_date}</Line>}
              {d.categories.length > 0 && <Line label="Categories">{d.categories.slice(0, 3).join(', ')}</Line>}
            </dl>
            {d.exchanges.length > 0 && (
              <>
                <h3 className="mt-3 text-xs text-soft">Largest exchanges for it</h3>
                <dl>
                  {d.exchanges.slice(0, 6).map((e) => (
                    <Line key={e.name} label={`${e.name} (${e.pairs.slice(0, 2).join(', ')})`}>
                      {big(e.volume)}
                    </Line>
                  ))}
                </dl>
              </>
            )}
            {d.homepage && (
              <a href={d.homepage} target="_blank" rel="noreferrer noopener" className="mt-2 inline-block text-sm underline decoration-edge underline-offset-2 hover:text-brass">
                Official website
              </a>
            )}
          </>
        )}
      </Load>
    </Panel>
  );
}

function NewsPanel({ id, name }: { id: string; name: string }) {
  const q = useNews({ asset: id }, 8);
  return (
    <Panel title={`News that mentions ${name}`}>
      <Load query={q}>{(d) => (d.stories.length ? d.stories.map((s) => <StoryLine key={s.id} story={s} />) : <p className="text-sm text-soft">No story in the feeds mentions it at the moment.</p>)}</Load>
    </Panel>
  );
}
