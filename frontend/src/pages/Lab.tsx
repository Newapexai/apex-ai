import { Lock, LockOpen, Target } from 'lucide-react';
import { useState } from 'react';
import { api } from '@/api/client';
import { PHONE } from '@/lib/phone';
import { useAction, useAiStatus, useLab, usePredictions } from '@/api/hooks';
import type { Asset, Horizon, LabAuthor, LabAuto, Prediction } from '@/api/types';
import { assetPath } from '@/components/assets';
import { LINES } from '@/components/charts';
import { Change, Empty, Line, Load, Notice, Page, Panel } from '@/components/data';
import { AssetSearch } from '@/components/SearchDialog';
import { Table, type Column } from '@/components/Table';
import { Button, cx, IconButton, Segmented, Switch, useToast } from '@/components/ui';
import { dateTime, idName, num, pct, plural, price, until } from '@/lib/format';
import { useNow } from '@/lib/ui-settings';
import { Link } from 'react-router-dom';
import { X } from 'lucide-react';

const share = (v: number | null | undefined) => pct(v == null ? null : v * 100, false, 0);
const author = (a: string) => (a.startsWith('ai:') ? a.slice(3) : 'Simple rules');
const HORIZONS: [Horizon, string][] = [['24h', '24 hours'], ['7d', '7 days'], ['30d', '30 days']];

export default function Lab() {
  const q = useLab();
  return (
    <Page important title="Forecast lab" intro="Every forecast is written down before the outcome is known and scored afterwards. Nobody can edit or delete it, so a good record means something.">
      <div className="grid items-start gap-3 xl:grid-cols-[minmax(0,1fr)_23rem]">
        <div className="min-w-0 space-y-3">
          <Load query={q} rows={6}>
            {(lab) =>
              lab.authors.length ? (
                <>
                  <Comparison authors={lab.authors} />
                  <div className="grid gap-3 md:grid-cols-2">
                    {lab.authors.map((a) => (
                      <Panel key={a.author} title={author(a.author)}>
                        <Groups a={a} />
                      </Panel>
                    ))}
                  </div>
                </>
              ) : (
                <Panel>
                  <Empty title="No forecasts yet">Record the first one on the right. Automatic forecasts start with the next daily run.</Empty>
                </Panel>
              )
            }
          </Load>
          <Record />
        </div>
        <div className="space-y-3">
          <NewForecast />
          {q.data && (
            <Panel title="Integrity of the record">
              <p className={cx('flex items-start gap-2 text-sm', !q.data.integrity.ok && 'text-bad')}>
                {q.data.integrity.ok ? <Lock size={16} className="mt-0.5 shrink-0 text-brass" aria-hidden /> : <LockOpen size={16} className="mt-0.5 shrink-0" aria-hidden />}
                {q.data.integrity.ok
                  ? `${plural(q.data.integrity.checked, 'forecast')} checked. Each one carries a fingerprint of the one before it, and all of them match.`
                  : `The chain breaks at forecast ${q.data.integrity.broken_at}. Someone changed the database outside the app, so these scores cannot be trusted.`}
              </p>
            </Panel>
          )}
          {q.data && <Auto auto={q.data.auto} />}
        </div>
      </div>
    </Page>
  );
}

function Comparison({ authors }: { authors: LabAuthor[] }) {
  const scored = authors.filter((a) => a.resolved);
  return (
    <Panel title="Accuracy" footer="The bar shows the range that contains the true hit rate with 95% confidence. A coin flip gets about 50% on up or down.">
      {!scored.length && <p className="text-sm text-soft">{plural(authors.reduce((n, a) => n + a.total, 0), 'forecast is', 'forecasts are')} waiting for the outcome. The first scores appear when the shortest one is due.</p>}
      {scored.length > 0 && (
        <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Accuracy of each author">
          <table className="dense w-full min-w-[34rem] text-right text-sm">
            <thead className="text-xs text-soft">
              <tr>
                <th className="py-1 text-left font-medium">Author</th>
                <th className="w-2/5 px-3 text-left font-medium">Direction right</th>
                <th className="font-medium">Scored</th>
                <th className="px-3 font-medium" title="Average distance between the expected and the real return, in percentage points">
                  Error
                </th>
                <th className="font-medium" title="How much smaller the error is than when always forecasting no change. Below zero is worse than that.">
                  Skill
                </th>
                <th className="pl-3 font-medium" title="Mean squared error of the stated confidence. 0.25 equals always saying 50%. Lower is better.">
                  Brier
                </th>
              </tr>
            </thead>
            <tbody>
              {scored.map((a) => (
                <tr key={a.author} className="border-t border-line">
                  <th scope="row" className="max-w-40 truncate py-2 text-left font-semibold">
                    {author(a.author)}
                  </th>
                  <td className="px-3">
                    <div className="flex items-center gap-2">
                      <span className="w-9 font-semibold">{share(a.accuracy)}</span>
                      <span className="relative h-4 flex-1" title={`Between ${share(a.accuracy_low)} and ${share(a.accuracy_high)}`}>
                        <span className="absolute inset-x-0 top-1/2 h-px bg-line" />
                        <span className="absolute inset-y-0 left-1/2 w-px bg-edge" />
                        <span className="absolute top-1/2 h-1.5 -translate-y-1/2 rounded-full bg-brass/40" style={{ left: `${a.accuracy_low! * 100}%`, width: `${(a.accuracy_high! - a.accuracy_low!) * 100}%` }} />
                        <span className="absolute top-1/2 size-2.5 -translate-1/2 rounded-full bg-brass" style={{ left: `${a.accuracy! * 100}%` }} />
                      </span>
                    </div>
                  </td>
                  <td>
                    {a.resolved} <span className="text-faint">of {a.total}</span>
                  </td>
                  <td className="px-3">{num(a.error)}</td>
                  <td>{a.skill == null ? '–' : pct(a.skill * 100, true, 0)}</td>
                  <td className="pl-3">{num(a.brier, 3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {scored.some((a) => !a.enough) && <p className="mt-2 text-sm text-warn">Fewer than 30 scored forecasts are too few to tell skill from luck.</p>}
        </div>
      )}
    </Panel>
  );
}

function Groups({ a }: { a: LabAuthor }) {
  const [by, setBy] = useState<'asset' | 'horizon' | 'regime'>('asset');
  if (!a.resolved) return <p className="text-sm text-soft">{plural(a.total, 'forecast')} recorded, none due yet.</p>;
  return (
    <>
      <Segmented label="Split by" value={by} onChange={setBy} options={[['asset', 'Asset'], ['horizon', 'Time'], ['regime', 'Market condition']]} />
      <dl className="mt-2">
        {a.by[by].map((g) => (
          <Line key={g.key} label={g.key}>
            {share(g.accuracy)} right <span className="text-faint">of {g.resolved}</span>
          </Line>
        ))}
      </dl>
      <Calibration bins={a.calibration ?? []} />
    </>
  );
}

/** Stated confidence against what happened. Points on the diagonal are honest. */
function Calibration({ bins }: { bins: NonNullable<LabAuthor['calibration']> }) {
  const size = 132;
  const at = (v: number) => v * size;
  return (
    <figure className="mt-3">
      <figcaption className="mb-1 text-xs text-soft">Stated confidence against reality</figcaption>
      <div className="flex items-start gap-4">
        <svg viewBox={`-2 -2 ${size + 4} ${size + 4}`} width={size} height={size} role="img" aria-label="Calibration chart. The table next to it holds the values." className="shrink-0">
          <rect width={size} height={size} fill="none" stroke="var(--line)" />
          <line x1="0" y1={size} x2={size} y2="0" stroke="var(--edge)" />
          {bins.map((b) => (
            <circle key={b.from} cx={at(b.said)} cy={size - at(b.was)} r={Math.min(9, 4 + Math.sqrt(b.n))} fill={LINES[0]} fillOpacity=".85" stroke="var(--panel)" strokeWidth="2">
              <title>{`Said ${share(b.said)}, was right ${share(b.was)} of ${b.n}`}</title>
            </circle>
          ))}
        </svg>
        <table className="dense text-right text-xs">
          <thead className="text-faint">
            <tr>
              <th className="pr-3 font-medium">Said</th>
              <th className="pr-3 font-medium">Was right</th>
              <th className="font-medium">Count</th>
            </tr>
          </thead>
          <tbody>
            {bins.map((b) => (
              <tr key={b.from}>
                <td className="pr-3">{share(b.said)}</td>
                <td className="pr-3">{share(b.was)}</td>
                <td>{b.n}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </figure>
  );
}

function NewForecast() {
  const [asset, setAsset] = useState<Asset>({ id: 'crypto:bitcoin', symbol: 'BTC', name: 'Bitcoin', kind: 'crypto' });
  const [horizon, setHorizon] = useState<Horizon>('24h');
  const ai = useAiStatus().data;
  const toast = useToast();
  const make = useAction<object, { predictions: Prediction[]; ai_error: string | null }>((body) => api('lab/forecast', { body }), ['lab']);
  return (
    <Panel title="Record a forecast">
      <div className="space-y-3">
        <p className="text-sm">
          <strong>{asset.symbol}</strong> <span className="text-soft">{asset.name}</span>
        </p>
        <AssetSearch placeholder="Another asset" onPick={setAsset} filter={(a) => a.kind !== 'dex'} />
        <Segmented label="Time span" value={horizon} onChange={setHorizon} options={HORIZONS} className="w-full" />
        {make.error && <Notice tone="warn">{make.error.message}</Notice>}
        <Button
          tone="primary"
          className="w-full"
          icon={<Target size={14} />}
          busy={make.isPending}
          onClick={() =>
            make.mutate(
              { asset_id: asset.id, horizon, use_ai: true },
              { onSuccess: (r) => toast({ title: `Recorded: ${r.predictions.map((p) => `${author(p.author)} says ${p.direction}`).join(', ')}`, body: r.ai_error ? `No forecast from a model: ${r.ai_error}` : undefined }) },
            )
          }
        >
          Record forecast
        </Button>
        <p className="text-xs text-faint">{PHONE ? 'Simple, fixed rules make the forecast. The app compares it with the real price when its time is up.' : ai?.available ? `The simple rules and ${ai.model} forecast at the same moment from the same price.` : 'Without a local model only the simple rules forecast. They are the yardstick a model has to beat.'}</p>
      </div>
    </Panel>
  );
}

function Auto({ auto }: { auto: LabAuto }) {
  const save = useAction<LabAuto>((body) => api('lab/auto', { method: 'PUT', body }), ['lab']);
  const set = (part: Partial<LabAuto>) => save.mutate({ ...auto, ...part });
  return (
    <Panel title="Automatic forecasts">
      <Switch label="Every day" help={PHONE ? 'On days when you open the app.' : 'Builds a track record without your help.'} checked={auto.enabled} onChange={(enabled) => set({ enabled })} />
      {!PHONE && <Switch label="Include the local model" checked={auto.use_ai} onChange={(use_ai) => set({ use_ai })} />}
      <div className="my-2 flex flex-wrap gap-1.5">
        {HORIZONS.map(([h, t]) => (
          <button key={h} type="button" aria-pressed={auto.horizons.includes(h)} onClick={() => set({ horizons: auto.horizons.includes(h) ? auto.horizons.filter((x) => x !== h) : [...auto.horizons, h] })} className={cx('h-7 rounded-md border px-2.5 text-xs pointer-coarse:h-10', auto.horizons.includes(h) ? 'border-brass text-ink' : 'border-line text-soft')}>
            {t}
          </button>
        ))}
      </div>
      <ul className="mb-2 flex flex-wrap gap-1.5">
        {auto.assets.map((a) => (
          <li key={a} className="flex items-center rounded-md bg-raised pl-2.5 text-sm">
            {idName(a)}
            <IconButton label={`Remove ${idName(a)}`} onClick={() => set({ assets: auto.assets.filter((x) => x !== a) })}>
              <X size={13} />
            </IconButton>
          </li>
        ))}
      </ul>
      {auto.assets.length < 20 && <AssetSearch placeholder="Add an asset" onPick={(a) => !auto.assets.includes(a.id) && set({ assets: [...auto.assets, a.id] })} filter={(a) => a.kind !== 'dex'} />}
      {save.error && <Notice tone="warn">{save.error.message}</Notice>}
    </Panel>
  );
}

function Record() {
  const q = usePredictions();
  const now = useNow();
  const columns: Column<Prediction>[] = [
    { key: 'id', label: 'No.', sort: (p) => p.id, render: (p) => <span className="text-faint" title={`Fingerprint ${p.hash}`}>{p.id}</span>, from: 'md' },
    { key: 'made', label: 'Made', left: true, sort: (p) => p.created_at, render: (p) => <span className="text-soft">{dateTime(p.created_at)}</span> },
    { key: 'asset', label: 'Asset', left: true, sort: (p) => p.symbol, render: (p) => <Link to={assetPath(p.asset_id)} className="font-semibold hover:text-brass">{p.symbol}</Link> },
    { key: 'author', label: 'Author', left: true, sort: (p) => p.author, render: (p) => <span className="block max-w-36 truncate" title={p.rationale}>{author(p.author)}</span> },
    { key: 'span', label: 'Span', left: true, sort: (p) => p.horizon, render: (p) => p.horizon, from: 'md' },
    { key: 'says', label: 'Forecast', sort: (p) => p.expected_return, render: (p) => (<>{p.direction} <Change value={p.expected_return} digits={1} /></>) },
    { key: 'conf', label: 'Confidence', sort: (p) => p.confidence, render: (p) => share(p.confidence), from: 'md' },
    { key: 'price', label: 'Price then', render: (p) => price(p.price), from: 'lg' },
    { key: 'real', label: 'Outcome', sort: (p) => p.actual_return, render: (p) => (p.actual_return === null ? <span className="text-faint">{p.due_at > now ? `due ${until(p.due_at, now)}` : 'waits for a price'}</span> : <Change value={p.actual_return} digits={1} />) },
    { key: 'ok', label: 'Right', sort: (p) => p.correct, render: (p) => (p.correct === null ? '' : p.correct ? 'Yes' : 'No') },
  ];
  return (
    <Panel flush title="The record" aside={PHONE ? undefined : <a href="/api/export/predictions" download className="text-xs text-soft hover:text-ink">Export as CSV</a>}>
      <div className={q.data?.length ? '' : 'px-(--pad)'}>
        <Load query={q}>{(rows) => (rows.length ? <Table label="Forecasts" rows={rows} columns={columns} rowKey={(p) => p.id} page={30} /> : <p className="pb-2 text-sm text-soft">Nothing recorded yet.</p>)}</Load>
      </div>
    </Panel>
  );
}
