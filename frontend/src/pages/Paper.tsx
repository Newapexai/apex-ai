import { Download, RotateCcw, Trash2 } from 'lucide-react';
import { useMemo, useState } from 'react';
import { api } from '@/api/client';
import { PHONE } from '@/lib/phone';
import { useAction, usePaperHistory, usePerformance, usePortfolio } from '@/api/hooks';
import type { Fill, PaperOrder, Position } from '@/api/types';
import { AssetName, assetPath, useAssetActions } from '@/components/assets';
import { LineChart, LINES } from '@/components/charts';
import { Change, Empty, Freshness, Load, Page, Panel, Price, Stat } from '@/components/data';
import { AssetSearch } from '@/components/SearchDialog';
import { Table, type Column } from '@/components/Table';
import { Button, Segmented, useConfirm, useToast } from '@/components/ui';
import { date, dateTime, money, num, pct, plural, price, quantity } from '@/lib/format';
import { Link } from 'react-router-dom';

const dollars = (v: number) => money(v);
const Signed = ({ value }: { value: number }) => <span className={value > 0.005 ? 'text-up' : value < -0.005 ? 'text-down' : 'text-soft'}>{money(value, true)}</span>;

export default function Paper() {
  const q = usePortfolio();
  const perf = usePerformance();
  const { trade } = useAssetActions();
  const toast = useToast();
  const [confirm, dialog] = useConfirm();
  const [tab, setTab] = useState<'orders' | 'fills' | 'strategies'>('fills');
  const reset = useAction<void>(() => api('paper/reset', { body: {} }), ['paper']);
  const sets = useMemo(() => [{ label: 'Simulated equity', color: LINES[0], data: (perf.data?.equity ?? []).map((e) => ({ ts: e.ts, value: e.equity })) }], [perf.data]);
  const falls = useMemo(() => [{ label: 'Fall from the highest value', color: LINES[1], data: (perf.data?.equity ?? []).map((e) => ({ ts: e.ts, value: e.drawdown })) }], [perf.data]);
  const [chart, setChart] = useState<'equity' | 'fall'>('equity');
  const percent = useMemo(() => (v: number) => pct(v), []);

  const columns: Column<Position>[] = [
    { key: 'name', label: 'Position', left: true, sort: (p) => p.symbol, render: (p) => <AssetName id={p.asset_id} symbol={p.symbol} name="" /> },
    { key: 'quantity', label: 'Quantity', render: (p) => quantity(p.quantity) },
    { key: 'cost', label: 'Average cost', render: (p) => price(p.average_cost), from: 'md' },
    { key: 'price', label: 'Price', render: (p) => <Price value={p.price} /> },
    { key: 'value', label: 'Value', sort: (p) => p.value, render: (p) => money(p.value) },
    { key: 'weight', label: 'Share', title: 'Share of equity', sort: (p) => p.weight, render: (p) => pct(p.weight, false, 1), from: 'md' },
    { key: 'pnl', label: 'Open result', sort: (p) => p.unrealized, render: (p) => <Signed value={p.unrealized} /> },
    { key: 'pct', label: 'In %', sort: (p) => p.unrealized_pct, render: (p) => <Change value={p.unrealized_pct} /> },
    { key: 'fresh', label: 'Price from', render: (p) => (p.provenance ? <Freshness of={p.provenance} /> : <span className="text-xs text-warn">no price, last fill used</span>), from: 'xl' },
    { key: 'act', label: '', render: (p) => <Button tone="quiet" className="relative z-10 min-h-7" onClick={() => trade(p.asset_id, 'sell')}>Sell</Button> },
  ];

  return (
    <Page
      title="Paper trading"
      important
      wideActions
      intro={`Virtual money at ${PHONE ? 'market' : 'current market'} prices, with fees and slippage like at a real exchange. No order ever leaves this ${PHONE ? 'phone' : 'PC'}.`}
      actions={
        <div className="w-72 max-md:w-full">
          <AssetSearch placeholder="Buy: find an asset" onPick={(a) => trade(a.id)} filter={(a) => a.kind !== 'index'} />
        </div>
      }
    >
      <div className="space-y-3">
        <Panel>
          <Load query={q}>
            {(p) => (
              <div className="grid gap-6 lg:grid-cols-[20rem_1fr]">
                <div>
                  <p className="text-xs text-soft">Simulated equity</p>
                  <p className="dense text-2xl font-semibold">{money(p.equity)}</p>
                  <p className="text-sm">
                    <Change value={p.day_change_pct} arrow /> <span className="text-soft">today ({money(p.day_change, true)})</span>
                  </p>
                  <dl className="mt-4 grid grid-cols-2 gap-x-6 gap-y-3">
                    <Stat label="Cash" note={p.available_cash < p.cash - 0.005 ? `${money(p.available_cash)} not reserved` : undefined}>
                      {money(p.cash)}
                    </Stat>
                    <Stat label="In positions">{money(p.positions_value)}</Stat>
                    <Stat label="Open result">
                      <Signed value={p.unrealized} />
                    </Stat>
                    <Stat label="Closed result">
                      <Signed value={p.realized} />
                    </Stat>
                    <Stat label="Since the start" note={`from ${money(p.starting_cash)} on ${date(p.opened_at)}`}>
                      <Change value={p.total_return_pct} />
                    </Stat>
                    <Stat label="Fees paid">{money(p.fees)}</Stat>
                    <Stat label="Largest fall">{pct(perf.data?.max_drawdown)}</Stat>
                    <Stat label="Winning trades" note={perf.data ? `${plural(perf.data.closed_trades, 'closed trade')}` : undefined}>
                      {pct(perf.data?.win_rate, false, 0)}
                    </Stat>
                    <Stat label="Profit factor" note="gains divided by losses">
                      {num(perf.data?.profit_factor)}
                    </Stat>
                    <Stat label="Sharpe ratio" note={(perf.data?.days ?? 0) < 30 ? 'needs 30 days' : 'daily values'}>
                      {num(perf.data?.sharpe)}
                    </Stat>
                  </dl>
                  {!p.complete && <p className="mt-3 text-xs text-warn">Some prices are missing. Those positions count at their last fill price.</p>}
                </div>
                <div className="min-w-0">
                  <Segmented label="Chart" value={chart} onChange={setChart} options={[['equity', 'Equity'], ['fall', 'Falls']]} className="mb-2" />
                  {(perf.data?.equity.length ?? 0) > 2 ? (
                    <LineChart sets={chart === 'equity' ? sets : falls} format={chart === 'equity' ? dollars : percent} height="h-80" label="Value of the simulated account over time" />
                  ) : (
                    <Empty title="The curve grows from here">The value of the account is recorded every 15 minutes while APEX AI runs, and after each trade.</Empty>
                  )}
                </div>
              </div>
            )}
          </Load>
        </Panel>

        <Panel flush title="Open positions">
          <div className={q.data?.positions.length ? '' : 'px-(--pad)'}>
            <Load query={q}>
              {(p) =>
                p.positions.length ? (
                  <Table
                    label="Open positions"
                    rows={p.positions}
                    columns={columns}
                    rowKey={(x) => x.asset_id}
                    initial={{ key: 'value', down: true }}
                    mobile={(x) => (
                      <div className="dense flex items-center gap-3">
                        <div className="min-w-0 flex-1">
                          <AssetName id={x.asset_id} symbol={x.symbol} name={`${quantity(x.quantity)} at ${price(x.average_cost)}`} stacked />
                        </div>
                        <div className="text-right">
                          <span className="block">{money(x.value)}</span>
                          <span className="text-xs">
                            <Signed value={x.unrealized} /> <Change value={x.unrealized_pct} />
                          </span>
                        </div>
                        <Button className="relative z-10" onClick={() => trade(x.asset_id, 'sell')}>
                          Sell
                        </Button>
                      </div>
                    )}
                  />
                ) : (
                  <Empty title="No open positions">Find an asset in the field above and buy it with virtual money.</Empty>
                )
              }
            </Load>
          </div>
        </Panel>

        {!!q.data?.open_orders.length && (
          <Panel flush title="Waiting orders">
            <OpenOrders rows={q.data.open_orders} />
          </Panel>
        )}

        <Panel
          flush
          title="History"
          aside={<Segmented label="History" value={tab} onChange={setTab} options={[['fills', 'Trades'], ['orders', 'Orders'], ['strategies', 'By strategy']]} />}
          footer={
            <span className="flex flex-wrap gap-4">
              {!PHONE && (
                <>
                  <a href="/api/export/fills" download className="inline-flex items-center gap-1 text-soft hover:text-ink">
                    <Download size={13} aria-hidden /> Trades as CSV
                  </a>
                  <a href="/api/export/equity" download className="inline-flex items-center gap-1 text-soft hover:text-ink">
                    <Download size={13} aria-hidden /> Equity as CSV
                  </a>
                </>
              )}
              <button
                type="button"
                className="ml-auto inline-flex items-center gap-1 text-soft hover:text-bad pointer-coarse:min-h-8"
                onClick={() =>
                  confirm({
                    title: 'Start a new account?',
                    text: `Positions and open orders are closed and the account starts again with the cash set in Settings. ${PHONE ? 'Earlier trades are deleted.' : 'Earlier trades stay in the export.'}`,
                    action: 'Start again',
                    run: () => reset.mutate(undefined, { onSuccess: () => toast({ title: 'New paper account' }) }),
                  })
                }
              >
                <RotateCcw size={13} aria-hidden /> Start a new account
              </button>
            </span>
          }
        >
          {tab === 'strategies' ? <Strategies /> : <History tab={tab} />}
        </Panel>
      </div>
      {dialog}
    </Page>
  );
}

function OpenOrders({ rows }: { rows: PaperOrder[] }) {
  const cancel = useAction<number>((id) => api(`paper/orders/${id}`, { method: 'DELETE' }), ['paper']);
  const text = (o: PaperOrder) => `${o.side === 'buy' ? 'Buy' : 'Sell'} ${quantity(o.quantity)} ${o.type === 'limit' ? `at ${price(Number(o.limit_price))}` : 'at market open'}`;
  return (
    <ul>
      {rows.map((o) => (
        <li key={o.id} className="dense flex items-center gap-3 border-t border-line px-(--pad) py-1.5 text-sm">
          <Link to={assetPath(o.asset_id)} className="w-16 font-semibold hover:text-brass">
            {o.symbol}
          </Link>
          <span className="flex-1">{text(o)}</span>
          <span className="text-xs text-faint max-sm:hidden">since {dateTime(o.created_at)}</span>
          <Button tone="quiet" icon={<Trash2 size={14} />} busy={cancel.isPending && cancel.variables === o.id} onClick={() => cancel.mutate(o.id)}>
            Cancel
          </Button>
        </li>
      ))}
    </ul>
  );
}

function History({ tab }: { tab: 'orders' | 'fills' }) {
  const q = usePaperHistory();
  const fills: Column<Fill>[] = [
    { key: 'ts', label: 'Time', left: true, sort: (f) => f.ts, render: (f) => <span className="text-soft">{dateTime(f.ts)}</span> },
    { key: 'what', label: 'Trade', left: true, sort: (f) => f.symbol, render: (f) => `${f.side === 'buy' ? 'Bought' : 'Sold'} ${quantity(f.quantity)} ${f.symbol}` },
    { key: 'price', label: 'Price', render: (f) => price(Number(f.price)) },
    { key: 'fee', label: 'Fee', render: (f) => money(Number(f.fee)), from: 'md' },
    { key: 'slip', label: 'Slippage', render: (f) => money(Number(f.slippage_cost)), from: 'lg' },
    { key: 'pnl', label: 'Result', sort: (f) => Number(f.realized_pnl), render: (f) => (f.side === 'sell' ? <Signed value={Number(f.realized_pnl)} /> : <span className="text-faint">–</span>) },
    { key: 'strategy', label: 'Strategy', left: true, render: (f) => <span className="text-soft">{f.strategy || '–'}</span>, from: 'lg' },
    { key: 'source', label: 'Quote from', left: true, render: (f) => <span className="text-faint">{f.quote_source}</span>, from: 'xl' },
  ];
  const orders: Column<PaperOrder>[] = [
    { key: 'ts', label: 'Placed', left: true, sort: (o) => o.created_at, render: (o) => <span className="text-soft">{dateTime(o.created_at)}</span> },
    { key: 'what', label: 'Order', left: true, sort: (o) => o.symbol, render: (o) => `${o.side === 'buy' ? 'Buy' : 'Sell'} ${quantity(o.quantity)} ${o.symbol}` },
    { key: 'type', label: 'Type', left: true, render: (o) => (o.type === 'limit' ? `limit ${price(Number(o.limit_price))}` : 'market') },
    { key: 'status', label: 'Status', left: true, sort: (o) => o.status, render: (o) => o.status },
    { key: 'note', label: 'Note', left: true, flex: true, render: (o) => <span className="text-soft">{o.note}</span>, from: 'md' },
  ];
  const none = <div className="px-(--pad)"><Empty title="Nothing here yet">Simulated trades appear here with their price, fee and slippage.</Empty></div>;
  return (
    <div className={q.data ? '' : 'px-(--pad)'}>
      <Load query={q}>
        {(h) =>
          tab === 'fills'
            ? h.fills.length ? <Table label="Trades" rows={h.fills} columns={fills} rowKey={(f) => f.id} initial={{ key: 'ts', down: true }} page={25} /> : none
            : h.orders.length ? <Table label="Orders" rows={h.orders} columns={orders} rowKey={(o) => o.id} initial={{ key: 'ts', down: true }} page={25} /> : none
        }
      </Load>
    </div>
  );
}

function Strategies() {
  const q = usePerformance();
  type Row = NonNullable<typeof q.data>['strategies'][number];
  const columns: Column<Row>[] = [
    { key: 's', label: 'Strategy', left: true, sort: (r) => r.strategy, render: (r) => r.strategy },
    { key: 'fills', label: 'Trades', sort: (r) => r.fills, render: (r) => r.fills },
    { key: 'closed', label: 'Closed', sort: (r) => r.closed, render: (r) => r.closed },
    { key: 'win', label: 'Winning', sort: (r) => r.win_rate, render: (r) => pct(r.win_rate, false, 0) },
    { key: 'pnl', label: 'Closed result', sort: (r) => r.realized, render: (r) => <Signed value={r.realized} /> },
    { key: 'best', label: 'Best', sort: (r) => r.best, render: (r) => money(r.best, true), from: 'md' },
    { key: 'worst', label: 'Worst', sort: (r) => r.worst, render: (r) => money(r.worst, true), from: 'md' },
    { key: 'fees', label: 'Fees', sort: (r) => r.fees, render: (r) => money(r.fees), from: 'md' },
  ];
  return (
    <div className={q.data ? '' : 'px-(--pad)'}>
      <Load query={q}>{(p) => (p.strategies.length ? <Table label="Results by strategy" rows={p.strategies} columns={columns} rowKey={(r) => r.strategy} initial={{ key: 'pnl', down: true }} /> : <div className="px-(--pad)"><Empty title="No strategies yet">Name a strategy in the order form to compare results.</Empty></div>)}</Load>
    </div>
  );
}
