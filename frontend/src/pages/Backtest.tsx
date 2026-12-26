import { Play, Plus, Trash2, X } from 'lucide-react';
import { useMemo, useState } from 'react';
import { api } from '@/api/client';
import { useAction, useBacktest, useBacktests, useCatalogue, useStatus } from '@/api/hooks';
import type { Backtest, BacktestConfig, Catalogue, Condition, Interval, Op, Operand, Rules, Strategy, Trade } from '@/api/types';
import { LineChart, LINES } from '@/components/charts';
import { Change, Empty, Failure, Load, Notice, Page, Panel } from '@/components/data';
import { AssetSearch } from '@/components/SearchDialog';
import { Table, type Column } from '@/components/Table';
import { Button, Field, IconButton, Segmented } from '@/components/ui';
import { dateTime, money, num, pct, price, utcDate } from '@/lib/format';

const OPS: [Op, string][] = [['above', 'is above'], ['below', 'is below'], ['crosses_above', 'crosses above'], ['crosses_below', 'crosses below']];
const DAY = 86400;
const isoDay = (ts: number) => new Date(ts * 1000).toISOString().slice(0, 10);
const LIMIT: Record<Interval, number> = { '5m': 60, '15m': 180, '1h': 730, '4h': 1500, '1d': 5000, '1w': 5000 };

export default function BacktestPage() {
  const catalogue = useCatalogue();
  return (
    <Page important title="Backtesting" intro="Tests a rule on past prices. A signal at the close of one bar is traded at the open of the next, with fees and slippage. Past results do not predict future ones.">
      <Load query={catalogue} rows={10}>{(c) => <Workbench catalogue={c} />}</Load>
    </Page>
  );
}

function Workbench({ catalogue }: { catalogue: Catalogue }) {
  const [strategy, setStrategy] = useState<Strategy>(catalogue.presets[0]!.strategy);
  const [assets, setAssets] = useState([{ id: 'crypto:bitcoin', symbol: 'BTC' }]);
  const phone = useStatus().data?.phone;
  const [interval, setInterval] = useState<Interval>('1d');
  const now = Math.floor(Date.now() / 1000);
  const [start, setStart] = useState(isoDay(now - 1095 * DAY));
  const [end, setEnd] = useState('');
  const [money_, setMoney] = useState({ starting_cash: '10000', fee_bps: '10', slippage_bps: '5', position_pct: '100', max_positions: '1' });
  const [current, setCurrent] = useState<number | null>(null);
  const history = useBacktests();
  const shown = current ?? history.data?.[0]?.id ?? null;
  const result = useBacktest(shown);
  const run = useAction<object, Backtest>((body) => api('backtests', { body }), ['backtests']);
  const remove = useAction<number>((id) => api(`backtests/${id}`, { method: 'DELETE' }), ['backtests']);

  const submit = () =>
    run.mutate(
      { strategy, assets: assets.map((a) => a.id), interval, start: Date.parse(start) / 1000, end: end ? Date.parse(end) / 1000 + DAY : null, ...Object.fromEntries(Object.entries(money_).map(([k, v]) => [k, Number(v)])) },
      { onSuccess: (r) => setCurrent(r.id) },
    );
  const load = (c: BacktestConfig, symbols: Record<string, string>) => {
    setStrategy(c.strategy);
    setAssets(c.assets.map((id) => ({ id, symbol: symbols[id] ?? id.split(':')[1]! })));
    setInterval(c.interval);
    setStart(isoDay(c.start));
    setEnd(c.end ? isoDay(c.end - DAY) : '');
    setMoney({ starting_cash: String(c.starting_cash), fee_bps: String(c.fee_bps), slippage_bps: String(c.slippage_bps), position_pct: String(c.position_pct), max_positions: String(c.max_positions) });
  };
  const preset = catalogue.presets.find((p) => p.strategy.name === strategy.name);

  return (
    <div className="grid items-start gap-3 xl:grid-cols-[25rem_minmax(0,1fr)]">
      <form className="space-y-3" onSubmit={(e) => (e.preventDefault(), submit())}>
        <Panel title="Strategy">
          <div className="space-y-3">
            <Field label="Start from" help={preset?.description}>
              {(f) => (
                <select {...f} className="field" value={preset?.key ?? ''} onChange={(e) => setStrategy(catalogue.presets.find((p) => p.key === e.target.value)!.strategy)}>
                  {!preset && <option value="">Your own rules</option>}
                  {catalogue.presets.map((p) => (
                    <option key={p.key} value={p.key}>
                      {p.strategy.name}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Field label="Name">{(f) => <input {...f} required maxLength={60} className="field" value={strategy.name} onChange={(e) => setStrategy({ ...strategy, name: e.target.value })} />}</Field>
            <RuleEditor title="Buy when" rules={strategy.entry} catalogue={catalogue} onChange={(entry) => setStrategy({ ...strategy, entry })} />
            <RuleEditor title="Sell when" rules={strategy.exit} catalogue={catalogue} onChange={(exit) => setStrategy({ ...strategy, exit })} />
            <div className="grid grid-cols-2 gap-2">
              {(
                [
                  ['stop_loss_pct', 'Stop loss, %'],
                  ['trailing_stop_pct', 'Trailing stop, %'],
                  ['take_profit_pct', 'Take profit, %'],
                  ['max_bars', 'Sell after bars'],
                ] as const
              ).map(([k, label]) => (
                <Field key={k} label={label}>
                  {(f) => <input {...f} type="number" min={k === 'max_bars' ? 1 : 0.1} step={k === 'max_bars' ? 1 : 'any'} placeholder="off" className="field" value={strategy[k] ?? ''} onChange={(e) => setStrategy({ ...strategy, [k]: e.target.value ? Number(e.target.value) : null })} />}
                </Field>
              ))}
            </div>
          </div>
        </Panel>
        <Panel title="Data and account">
          <div className="space-y-3">
            <div>
              <p className="mb-1 text-xs text-soft">Assets</p>
              <ul className="mb-2 flex flex-wrap gap-1.5">
                {assets.map((a) => (
                  <li key={a.id} className="flex items-center rounded-md bg-raised pl-2.5 text-sm">
                    {a.symbol}
                    <IconButton label={`Remove ${a.symbol}`} disabled={assets.length === 1} onClick={() => setAssets(assets.filter((x) => x.id !== a.id))}>
                      <X size={13} />
                    </IconButton>
                  </li>
                ))}
              </ul>
              {assets.length < 12 && <AssetSearch placeholder="Add an asset" onPick={(a) => !assets.some((x) => x.id === a.id) && setAssets([...assets, a])} filter={(a) => a.kind !== 'dex'} />}
            </div>
            <div>
              <p className="mb-1 text-xs text-soft">Bars</p>
              <Segmented
                label="Bars"
                value={interval}
                onChange={(i) => {
                  setInterval(i);
                  const oldest = now - LIMIT[i] * DAY;
                  if (Date.parse(start) / 1000 < oldest) setStart(isoDay(oldest));
                }}
                options={[...(phone && !(phone.live && assets.every((a) => a.id.startsWith('crypto:'))) ? [] : ([['15m', '15 min']] as [Interval, string][])), ['1h', '1 h'], ['4h', '4 h'], ['1d', '1 day'], ['1w', '1 week']]}
                className="w-full"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <Field label="From">{(f) => <input {...f} type="date" required className="field" max={isoDay(now)} value={start} onChange={(e) => setStart(e.target.value)} />}</Field>
              <Field label="Until">{(f) => <input {...f} type="date" className="field" max={isoDay(now)} value={end} onChange={(e) => setEnd(e.target.value)} />}</Field>
              {(
                [
                  ['starting_cash', 'Starting cash, USD', 100],
                  ['position_pct', 'Cash per trade, %', 1],
                  ['fee_bps', 'Fee, 0.01%', 0],
                  ['slippage_bps', 'Slippage, 0.01%', 0],
                ] as const
              ).map(([k, label, min]) => (
                <Field key={k} label={label}>
                  {(f) => <input {...f} type="number" required min={min} step="any" className="field" value={money_[k]} onChange={(e) => setMoney({ ...money_, [k]: e.target.value })} />}
                </Field>
              ))}
              {assets.length > 1 && (
                <Field label="Positions at once">{(f) => <input {...f} type="number" min={1} max={12} className="field" value={money_.max_positions} onChange={(e) => setMoney({ ...money_, max_positions: e.target.value })} />}</Field>
              )}
            </div>
            {run.error && <Failure error={run.error} />}
            <Button type="submit" tone="primary" className="w-full" busy={run.isPending} icon={<Play size={13} fill="currentColor" />}>
              {run.isPending ? 'Loading history and running' : 'Run backtest'}
            </Button>
          </div>
        </Panel>
      </form>

      <div className="min-w-0 space-y-3">
        {shown === null ? (
          <Panel>
            <Empty title="No backtest yet">Choose a strategy and run it. The result is compared with simply buying and holding the same assets.</Empty>
          </Panel>
        ) : (
          <Load query={result} rows={12}>
            {(r) => <Result r={r} onReuse={() => load(r.config, Object.fromEntries(r.result.sources.map((s) => [s.asset_id, s.symbol])))} />}
          </Load>
        )}
        {!!history.data?.length && (
          <Panel title="Earlier runs">
            <ul className="dense">
              {history.data.map((b) => (
                <li key={b.id} className="flex items-center gap-3 border-b border-line text-sm last:border-0">
                  <button type="button" aria-current={b.id === shown} onClick={() => setCurrent(b.id)} className="flex min-w-0 flex-1 items-baseline gap-3 py-1.5 text-left hover:text-brass aria-current:font-semibold">
                    <span className="truncate">{b.name}</span>
                    <span className="truncate text-xs font-normal text-soft">
                      {b.assets.map((a) => a.split(':')[1]).join(', ')}, {b.interval}
                    </span>
                    <span className="ml-auto text-xs font-normal whitespace-nowrap text-faint max-sm:hidden">{dateTime(b.created_at)}</span>
                  </button>
                  <Change value={b.metrics.total_return} className="w-20 text-right" />
                  <IconButton label={`Delete run ${b.name}`} onClick={() => (remove.mutate(b.id), b.id === current && setCurrent(null))}>
                    <Trash2 size={14} />
                  </IconButton>
                </li>
              ))}
            </ul>
          </Panel>
        )}
      </div>
    </div>
  );
}

function RuleEditor({ title, rules, catalogue, onChange }: { title: string; rules: Rules; catalogue: Catalogue; onChange: (r: Rules) => void }) {
  const set = (i: number, c: Condition) => onChange({ ...rules, conditions: rules.conditions.map((x, j) => (j === i ? c : x)) });
  return (
    <fieldset className="rounded-md border border-line p-2">
      <legend className="flex items-center gap-2 px-1 text-sm font-semibold">
        {title}
        {rules.conditions.length > 1 && <Segmented label={`${title}: how many conditions must hold`} value={rules.match} onChange={(match) => onChange({ ...rules, match })} options={[['all', 'all hold'], ['any', 'one holds']]} />}
      </legend>
      <ul className="space-y-2">
        {rules.conditions.map((c, i) => (
          <li key={i} className="flex items-start gap-1">
            <div className="min-w-0 flex-1 space-y-1">
              <OperandEditor label="Left side" value={c.left} catalogue={catalogue} onChange={(left) => set(i, { ...c, left })} />
              <select aria-label="Comparison" className="field" value={c.op} onChange={(e) => set(i, { ...c, op: e.target.value as Op })}>
                {OPS.map(([k, t]) => (
                  <option key={k} value={k}>
                    {t}
                  </option>
                ))}
              </select>
              <OperandEditor label="Right side" value={c.right} catalogue={catalogue} onChange={(right) => set(i, { ...c, right })} />
            </div>
            <IconButton label="Remove condition" onClick={() => onChange({ ...rules, conditions: rules.conditions.filter((_, j) => j !== i) })}>
              <X size={14} />
            </IconButton>
          </li>
        ))}
      </ul>
      {rules.conditions.length < 6 && (
        <Button
          tone="quiet"
          className="mt-1"
          icon={<Plus size={13} />}
          onClick={() => onChange({ ...rules, conditions: [...rules.conditions, { left: { kind: 'price', field: 'close' }, op: 'above', right: { kind: 'indicator', name: 'sma', params: { period: 200 }, output: '', multiplier: 1 } }] })}
        >
          Add condition
        </Button>
      )}
    </fieldset>
  );
}

function OperandEditor({ value: v, onChange, catalogue, label }: { value: Operand; onChange: (o: Operand) => void; catalogue: Catalogue; label: string }) {
  const spec = v.kind === 'indicator' ? catalogue.indicators.find((i) => i.name === v.name) : undefined;
  const choose = (key: string) => {
    const [kind, name] = key.split('.') as [string, string];
    if (kind === 'price') onChange({ kind: 'price', field: name as 'close' });
    else if (kind === 'value') onChange({ kind: 'value', value: 50 });
    else {
      const s = catalogue.indicators.find((i) => i.name === name)!;
      onChange({ kind: 'indicator', name, params: Object.fromEntries(s.params.map((p) => [p.name, p.default])), output: s.outputs.length > 1 ? s.outputs[0]! : '', multiplier: 1 });
    }
  };
  return (
    <div className="flex gap-1">
      <select aria-label={label} className="field min-w-0 flex-[2]" value={v.kind === 'price' ? `price.${v.field}` : v.kind === 'value' ? 'value.' : `indicator.${v.name}`} onChange={(e) => choose(e.target.value)}>
        <optgroup label="Price">
          {['close', 'open', 'high', 'low'].map((p) => (
            <option key={p} value={`price.${p}`}>
              {p[0]!.toUpperCase() + p.slice(1)}
            </option>
          ))}
        </optgroup>
        <optgroup label="Indicator">
          {catalogue.indicators.map((i) => (
            <option key={i.name} value={`indicator.${i.name}`}>
              {i.label}
            </option>
          ))}
        </optgroup>
        <option value="value.">A fixed number</option>
      </select>
      {v.kind === 'value' && <input aria-label="Number" type="number" step="any" required className="field flex-1" value={v.value} onChange={(e) => onChange({ kind: 'value', value: Number(e.target.value) })} />}
      {v.kind === 'indicator' && spec && (
        <>
          {spec.params.map((p) => (
            <input key={p.name} aria-label={`${spec.label} ${p.name}`} title={p.name} type="number" min={p.min} max={p.max} step="any" required className="field min-w-0 flex-1 px-1.5" value={v.params[p.name] ?? p.default} onChange={(e) => onChange({ ...v, params: { ...v.params, [p.name]: Number(e.target.value) } })} />
          ))}
          {spec.outputs.length > 1 && (
            <select aria-label={`${spec.label} line`} className="field min-w-0 flex-1" value={v.output || spec.outputs[0]} onChange={(e) => onChange({ ...v, output: e.target.value })}>
              {spec.outputs.map((o) => (
                <option key={o}>{o}</option>
              ))}
            </select>
          )}
          {v.multiplier !== 1 && <input aria-label="Multiplied by" title="multiplied by" type="number" step="any" min={0.01} className="field min-w-0 flex-1 px-1.5" value={v.multiplier} onChange={(e) => onChange({ ...v, multiplier: Number(e.target.value) || 1 })} />}
        </>
      )}
    </div>
  );
}

const percent = (v: number) => pct(v);
const dollars = (v: number) => money(v);

function Result({ r, onReuse }: { r: Backtest; onReuse: () => void }) {
  const { metrics: m, benchmark_metrics: b, curve, warnings, trades, halves, sources } = r.result;
  const [view, setView] = useState<'equity' | 'fall'>('equity');
  const equity = useMemo(
    () => [
      { label: 'Strategy', color: LINES[0], data: curve.map((p) => ({ ts: p.ts, value: p.equity })) },
      { label: 'Buy and hold', color: LINES[1], data: curve.map((p) => ({ ts: p.ts, value: p.benchmark })) },
    ],
    [curve],
  );
  const falls = useMemo(
    () => [
      { label: 'Strategy', color: LINES[0], data: curve.map((p) => ({ ts: p.ts, value: p.drawdown })) },
      { label: 'Buy and hold', color: LINES[1], data: curve.map((p) => ({ ts: p.ts, value: p.benchmark_drawdown })) },
    ],
    [curve],
  );
  const rows: [string, string, string][] = [
    ['Final value', money(m.final), money(b.final)],
    ['Total return', pct(m.total_return), pct(b.total_return)],
    ['Return a year', pct(m.annual_return), pct(b.annual_return)],
    ['Largest fall', pct(m.max_drawdown), pct(b.max_drawdown)],
    ['Volatility a year', pct(m.volatility, false, 1), pct(b.volatility, false, 1)],
    ['Sharpe ratio', num(m.sharpe), num(b.sharpe)],
    ['Sortino ratio', num(m.sortino), num(b.sortino)],
  ];
  const better = m.total_return - b.total_return;
  const name = Object.fromEntries(sources.map((s) => [s.asset_id, s.symbol]));
  const columns: Column<Trade>[] = [
    { key: 'asset', label: 'Asset', left: true, render: (t) => name[t.asset_id] ?? t.asset_id },
    { key: 'entry', label: 'Bought', left: true, sort: (t) => t.entry_ts, render: (t) => <span title={`Signal on the bar of ${utcDate(t.signal_ts)}`}>{utcDate(t.entry_ts)}</span> },
    { key: 'ep', label: 'at', render: (t) => price(t.entry_price), from: 'md' },
    { key: 'exit', label: 'Sold', left: true, sort: (t) => t.exit_ts, render: (t) => utcDate(t.exit_ts) },
    { key: 'xp', label: 'at', render: (t) => price(t.exit_price), from: 'md' },
    { key: 'bars', label: 'Bars', sort: (t) => t.bars, render: (t) => t.bars, from: 'md' },
    { key: 'ret', label: 'Result', sort: (t) => t.return_pct, render: (t) => <Change value={t.return_pct} /> },
    { key: 'why', label: 'Reason', left: true, render: (t) => <span className="text-soft">{t.reason}</span>, from: 'lg' },
  ];
  return (
    <>
      <Panel
        title={
          <span>
            {r.name}{' '}
            <span className="font-normal text-soft">
              on {sources.map((s) => s.symbol).join(', ')}, {utcDate(sources[0]?.from)} to {utcDate(sources[0]?.to)}
            </span>
          </span>
        }
        aside={
          <Button tone="quiet" onClick={onReuse}>
            Edit these settings
          </Button>
        }
      >
        <p className="mb-3 text-md">
          The strategy made <strong>{pct(m.total_return, true, 1)}</strong>. Buying and holding made <strong>{pct(b.total_return, true, 1)}</strong>, so the rule {Math.abs(better) < 1 ? 'made no real difference' : better > 0 ? 'did better' : 'did worse'} in this period.
        </p>
        <Segmented label="Chart" value={view} onChange={setView} options={[['equity', 'Value'], ['fall', 'Falls']]} className="mb-2" />
        <LineChart daily={r.config.interval === '1d' || r.config.interval === '1w'} sets={view === 'equity' ? equity : falls} format={view === 'equity' ? dollars : percent} height="h-72" label="Strategy against buy and hold" />
      </Panel>
      {warnings.length > 0 && (
        <Notice tone="warn">
          {warnings.map((w) => (
            <span key={w} className="block">
              {w}
            </span>
          ))}
        </Notice>
      )}
      <div className="grid gap-3 md:grid-cols-2">
        <Panel title="Against buy and hold">
          <table className="dense w-full text-right text-sm">
            <thead>
              <tr className="text-xs text-soft">
                <th />
                <th className="py-1 font-medium">Strategy</th>
                <th className="font-medium">Buy and hold</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(([label, x, y]) => (
                <tr key={label} className="border-t border-line">
                  <th scope="row" className="py-1 text-left font-normal text-soft">
                    {label}
                  </th>
                  <td>{x}</td>
                  <td>{y}</td>
                </tr>
              ))}
              {halves.map((h) => (
                <tr key={h.label} className="border-t border-line">
                  <th scope="row" className="py-1 text-left font-normal text-soft">
                    {h.label}
                  </th>
                  <td>{pct(h.strategy)}</td>
                  <td>{pct(h.benchmark)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
        <Panel title="Trades">
          <table className="dense w-full text-right text-sm">
            <tbody>
              {(
                [
                  ['Closed trades', m.trades],
                  ['Winning', pct(m.win_rate, false, 0)],
                  ['Average trade', pct(m.average_return)],
                  ['Average win', pct(m.average_win)],
                  ['Average loss', pct(m.average_loss)],
                  ['Profit factor', num(m.profit_factor)],
                  ['Average length', m.average_bars === null ? '–' : `${num(m.average_bars, 0)} bars`],
                  ['Time invested', pct(m.exposure, false, 0)],
                  ['Still open at the end', r.result.open_at_end],
                ] as const
              ).map(([label, v]) => (
                <tr key={label} className="border-b border-line last:border-0">
                  <th scope="row" className="py-1 text-left font-normal text-soft">
                    {label}
                  </th>
                  <td>{v}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
      </div>
      <Panel flush title="Every trade" footer={`Data: ${sources.map((s) => `${s.symbol} from ${s.source}${s.note ? ` (${s.note})` : ''}, ${s.bars} bars`).join('; ')}`}>
        {trades.length ? <Table label="Trades" rows={trades} columns={columns} rowKey={(t) => `${t.asset_id}${t.entry_ts}`} initial={{ key: 'entry', down: true }} page={20} /> : <div className="px-(--pad)"><Empty title="No trades">The buy rule never became true in this period.</Empty></div>}
      </Panel>
    </>
  );
}
