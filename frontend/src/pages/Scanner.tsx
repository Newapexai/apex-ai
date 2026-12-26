import { Play, SlidersHorizontal } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { api } from '@/api/client';
import { useAction, useScanner, useScannerConfig } from '@/api/hooks';
import type { ScannerConfig, ScanRow } from '@/api/types';
import { AssetName, assetPath, StarButton } from '@/components/assets';
import { Meter } from '@/components/charts';
import { Change, Empty, kindOf, Load, Notice, Page, Panel, Price } from '@/components/data';
import { Table, type Column } from '@/components/Table';
import { Button, cx, Dialog, Field, Segmented } from '@/components/ui';
import { ago, dateTime, price } from '@/lib/format';
import { useNow, usePhone } from '@/lib/ui-settings';
import { Factors } from './Asset';
import { Link } from 'react-router-dom';

const WAY = { up: 'text-up', down: 'text-down', mixed: 'text-soft', neutral: 'text-soft' };
const top = (r: ScanRow) => r.factors.filter((f) => f.points > 0).slice(0, 2);

export default function Scanner() {
  const q = useScanner();
  const now = useNow();
  const phone = usePhone();
  const [kind, setKind] = useState<'all' | 'crypto' | 'stock'>('all');
  const [way, setWay] = useState<'all' | 'up' | 'down'>('all');
  const [picked, setPicked] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const run = useAction<void>(() => api('scanner/run', { method: 'POST' }), ['scanner']);
  const progress = q.data?.progress;
  const latest = q.data?.latest;
  const rows = useMemo(() => (latest?.results ?? []).filter((r) => (kind === 'all' || (kindOf(r.asset.id) === 'crypto') === (kind === 'crypto')) && (way === 'all' || r.direction === way)), [latest, kind, way]);
  const chosen = rows.find((r) => r.asset.id === picked) ?? (phone ? undefined : rows[0]);

  const columns: Column<ScanRow>[] = [
    { key: 'star', label: '', left: true, render: (r) => <StarButton id={r.asset.id} symbol={r.asset.symbol} className="-ml-2" /> },
    { key: 'score', label: 'Score', sort: (r) => r.score, render: (r) => <strong>{r.score.toFixed(0)}</strong> },
    { key: 'bar', label: '', render: (r) => <Meter value={r.score} className="w-16" />, from: 'lg' },
    {
      key: 'asset',
      label: 'Asset',
      left: true,
      sort: (r) => r.asset.symbol,
      render: (r) => (
        <button type="button" onClick={() => setPicked(r.asset.id)} className="cell-link text-left hover:text-brass">
          <span className="font-semibold">{r.asset.symbol}</span> <span className="text-soft">{r.asset.name}</span>
        </button>
      ),
    },
    { key: 'way', label: 'Direction', left: true, sort: (r) => r.direction, render: (r) => <span className={WAY[r.direction]}>{r.direction}</span> },
    { key: 'why', label: 'Main reasons', left: true, flex: true, render: (r) => <span className="text-soft" title={top(r).map((f) => f.text).join('. ')}>{top(r).map((f) => f.label).join(', ') || 'nothing unusual'}</span>, from: 'md' },
    { key: 'change', label: 'Last day', sort: (r) => r.change_1d, render: (r) => <Change value={r.change_1d} /> },
    { key: 'delta', label: 'Since last scan', sort: (r) => r.score_change, render: (r) => <span className="text-soft">{r.score_change === null ? '–' : `${r.score_change > 0 ? '+' : r.score_change < 0 ? '−' : ''}${Math.abs(r.score_change).toFixed(0)}`}</span>, from: 'lg' },
  ];

  return (
    <Page
      title="Scanner"
      intro="Looks for unusual behaviour in daily prices and volume. The score says how unusual an asset is, not where its price will go."
      actions={
        <>
          <Button icon={<SlidersHorizontal size={14} />} onClick={() => setEditing(true)}>
            Weights and thresholds
          </Button>
          <Button tone="primary" icon={<Play size={13} fill="currentColor" />} busy={run.isPending || progress?.running} onClick={() => run.mutate()}>
            {progress?.running ? `Scanning ${progress.done} of ${progress.total}` : 'Scan now'}
          </Button>
        </>
      }
    >
      {run.error && <Notice tone="warn">{run.error.message}</Notice>}
      <Load query={q} rows={12}>
        {() =>
          !latest ? (
            <Panel>
              <Empty title={progress?.running ? 'The first scan is running' : 'No scan yet'}>
                It checks about 120 coins, stocks and funds. The first run takes a few minutes, because free data sources limit the pace. Later runs reuse stored history.
              </Empty>
            </Panel>
          ) : (
            <div className="grid items-start gap-3 lg:grid-cols-[minmax(0,1fr)_22rem]">
              <Panel
                flush
                title={
                  <span>
                    {rows.length} assets{' '}
                    <span className="font-normal text-soft">
                      scanned {ago(latest.finished_at, now)}
                      {latest.requested > latest.scanned && `, ${latest.requested - latest.scanned} without data`}
                    </span>
                  </span>
                }
                aside={
                  <span className="flex flex-wrap gap-2">
                    <Segmented label="Market" value={kind} onChange={setKind} options={[['all', 'All'], ['crypto', 'Crypto'], ['stock', 'Stocks']]} />
                    <Segmented label="Direction" value={way} onChange={setWay} options={[['all', 'Both'], ['up', 'Up'], ['down', 'Down']]} />
                  </span>
                }
                footer={`${latest.scanned} of ${latest.requested} assets had enough data. Finished ${dateTime(latest.finished_at)}.`}
              >
                <Table
                  label="Scanner results"
                  rows={rows}
                  columns={columns}
                  rowKey={(r) => r.asset.id}
                  initial={{ key: 'score', down: true }}
                  page={40}
                  selected={(r) => r.asset.id === chosen?.asset.id}
                  mobile={(r) => (
                    <button type="button" onClick={() => setPicked(r.asset.id)} className="dense flex w-full items-center gap-3 text-left">
                      <span className="w-8 text-right text-lg font-semibold">{r.score.toFixed(0)}</span>
                      <span className="min-w-0 flex-1">
                        <span className="font-semibold">{r.asset.symbol}</span> <span className="text-soft">{r.asset.name}</span>
                        <span className="block truncate text-xs text-soft">{top(r)[0]?.text ?? 'Nothing unusual'}</span>
                      </span>
                      <span className="text-right text-xs">
                        <Change value={r.change_1d} className="block" />
                        <span className={WAY[r.direction]}>{r.direction}</span>
                      </span>
                    </button>
                  )}
                />
              </Panel>
              {!phone && chosen && (
                <Panel title="Why this score" className="sticky top-3">
                  <Detail r={chosen} />
                </Panel>
              )}
            </div>
          )
        }
      </Load>
      {phone && chosen && (
        <Dialog title="Why this score" onClose={() => setPicked(null)}>
          <Detail r={chosen} />
        </Dialog>
      )}
      {editing && <Weights onClose={() => setEditing(false)} />}
    </Page>
  );
}

function Detail({ r }: { r: ScanRow }) {
  return (
    <>
      <div className="relative flex items-center justify-between gap-3">
        <AssetName id={r.asset.id} symbol={r.asset.symbol} name={r.asset.name} image={r.asset.image} stacked cover={false} />
        <p className="dense text-right">
          <Price value={r.price} className="block" />
          <Change value={r.change_1d} className="text-xs" />
        </p>
      </div>
      <p className="mt-3 flex items-baseline justify-between text-sm">
        <span>
          <strong className="dense text-xl">{r.score.toFixed(0)}</strong> <span className="text-soft">of {r.max_score.toFixed(0)} possible points</span>
        </span>
        <span className={cx(WAY[r.direction])}>{r.direction === 'mixed' ? 'mixed signals' : `mostly ${r.direction}`}</span>
      </p>
      <Meter value={r.score} max={r.max_score} className="my-1.5" />
      <Factors factors={r.factors} />
      <p className="mt-2 text-2xs text-faint">
        Daily bars from {r.source}. Close {price(r.price)}.
      </p>
      <Link to={assetPath(r.asset.id)} className="mt-2 inline-block text-sm underline decoration-edge underline-offset-2 hover:text-brass">
        Open chart and analysis
      </Link>
    </>
  );
}

function Weights({ onClose }: { onClose: () => void }) {
  const q = useScannerConfig();
  const [draft, setDraft] = useState<Record<string, { weight: string; threshold: string }>>({});
  useEffect(() => {
    if (q.data) setDraft(Object.fromEntries(Object.entries(q.data).map(([k, v]) => [k, { weight: String(v.weight), threshold: String(v.threshold) }])));
  }, [q.data]);
  const save = useAction<object, ScannerConfig>((body) => api('scanner/config', { method: 'PUT', body }), ['scanner-config']);
  return (
    <Dialog title="Weights and thresholds" onClose={onClose} wide>
      <Load query={q} rows={8}>
        {(cfg) => (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              save.mutate({ factors: Object.fromEntries(Object.entries(draft).map(([k, v]) => [k, { weight: Number(v.weight), threshold: Number(v.threshold) }])) }, { onSuccess: onClose });
            }}
          >
            <p className="mb-3 text-sm text-soft">Weights are scaled so that together they make 100. A weight of 0 switches a signal off. Changes apply from the next scan.</p>
            <div className="space-y-3">
              {Object.entries(cfg).map(([k, v]) => (
                <div key={k} className="grid grid-cols-2 items-start gap-3 border-b border-line pb-3 sm:grid-cols-[1fr_6rem_10rem]">
                  <p className="self-center text-sm max-sm:col-span-2">{v.label}</p>
                  <Field label="Weight">{(f) => <input {...f} type="number" min={0} max={100} step="any" required className="field" value={draft[k]?.weight ?? ''} onChange={(e) => setDraft({ ...draft, [k]: { ...draft[k]!, weight: e.target.value } })} />}</Field>
                  <Field label={`Threshold (${v.help})`}>{(f) => <input {...f} type="number" min={0} step="any" required className="field" value={draft[k]?.threshold ?? ''} onChange={(e) => setDraft({ ...draft, [k]: { ...draft[k]!, threshold: e.target.value } })} />}</Field>
                </div>
              ))}
            </div>
            {save.error && <Notice tone="warn">{save.error.message}</Notice>}
            <div className="mt-4 flex justify-between">
              <Button tone="quiet" onClick={() => setDraft(Object.fromEntries(Object.entries(cfg).map(([k, v]) => [k, { weight: String(v.default.weight), threshold: String(v.default.threshold) }])))}>
                Use defaults
              </Button>
              <Button type="submit" tone="primary" busy={save.isPending}>
                Save
              </Button>
            </div>
          </form>
        )}
      </Load>
    </Dialog>
  );
}
