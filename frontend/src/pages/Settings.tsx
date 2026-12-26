import { Check, Copy, Download, Smartphone, Trash2 } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState, type ReactNode } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { api } from '@/api/client';
import { useAction, useAiStatus, useDevices, useFeeds, usePaperConfig, useSettings, useStatus } from '@/api/hooks';
import type { AiStatus, Device, Feed, PaperConfig, ProviderHealth, UiSettings } from '@/api/types';
import { Failure, Load, Notice, Page, Panel } from '@/components/data';
import { Button, cx, Field, IconButton, Segmented, Switch, useConfirm, useToast } from '@/components/ui';
import { ago, date, dateTime, num, plural, span } from '@/lib/format';
import { PHONE } from '@/lib/phone';
import { pushActive, pushOff, pushOn, pushProblem } from '@/lib/push';
import { useNow, useUi } from '@/lib/ui-settings';
import { YourData } from '@/phone/YourData';

const ALL: [string, string, () => ReactNode][] = [
  ['appearance', 'Appearance', () => <Appearance />],
  ['sources', 'Data sources', () => <Sources />],
  ['refresh', 'Refresh rates', () => <Refresh />],
  ['ai', 'Local AI', () => <LocalAi />],
  ['notifications', 'Notifications', () => <Notifications />],
  ['devices', 'Devices', () => <Devices />],
  ['paper', 'Paper trading', () => <PaperRules />],
  ['news', 'News feeds', () => <Feeds />],
  ['data', PHONE ? 'Your data' : 'Backup and export', () => (PHONE ? <YourData /> : <DataSection />)],
];
/** These need the PC version. */
const PC_ONLY = ['refresh', 'ai', 'notifications', 'devices'];
const SECTIONS = ALL.filter(([id]) => !PHONE || !PC_ONLY.includes(id));

export default function Settings() {
  const { hash } = useLocation();
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView();
  }, [hash]);
  return (
    <Page title="Settings">
      <div className="grid items-start gap-6 lg:grid-cols-[11rem_minmax(0,52rem)]">
        <nav aria-label="Settings" className="sticky top-3 flex flex-col max-lg:hidden">
          {SECTIONS.map(([id, label]) => (
            <Link key={id} to={`#${id}`} className={cx('rounded-md px-2.5 py-1.5 text-sm', hash === `#${id}` ? 'bg-raised font-semibold' : 'text-soft hover:bg-hover hover:text-ink')}>
              {label}
            </Link>
          ))}
        </nav>
        <div className="min-w-0 space-y-3">
          {SECTIONS.map(([id, label, body]) => (
            <Panel key={id} id={id} title={label} className="scroll-mt-3">
              {body()}
            </Panel>
          ))}
          <About />
        </div>
      </div>
    </Page>
  );
}

function Appearance() {
  const { ui, change } = useUi();
  const row = <K extends keyof UiSettings>(key: K, label: string, options: [string, string][]) => (
    <div className="flex flex-wrap items-center justify-between gap-2 py-1.5">
      <span className="text-sm">{label}</span>
      <Segmented label={label} value={String(ui[key])} options={options} onChange={(v) => change({ [key]: v } as Partial<UiSettings>)} />
    </div>
  );
  return (
    <>
      {row('tone', 'Dark tone', [['charcoal', 'Charcoal'], ['graphite', 'Graphite'], ['black', 'Black (OLED)']])}
      {row('direction', 'Rising and falling', [['green-red', 'Green / red'], ['blue-orange', 'Blue / orange'], ['red-green', 'Red / green']])}
      {row('density', 'Row height', [['compact', 'Compact'], ['comfortable', 'Comfortable']])}
      <Switch label="Motion" help="Short highlights when a price changes. Your system setting for reduced motion always wins." checked={ui.motion} onChange={(motion) => change({ motion })} />
      <p className="mt-1 text-xs text-faint">Blue and orange stay apart for people with red-green colour blindness. Signs and arrows show the direction in every scheme.</p>
    </>
  );
}

const STATE: Record<string, [string, string]> = {
  ok: ['Working', 'text-ink'],
  degraded: ['Failing', 'text-warn'],
  down: ['Paused after failures', 'text-bad'],
  needs_key: ['Optional, needs a free key', 'text-faint'],
  unused: ['Not used yet', 'text-faint'],
};
const LINKS: Record<string, string> = {
  coingecko: 'https://www.coingecko.com', geckoterminal: 'https://www.geckoterminal.com', feargreed: 'https://alternative.me/crypto/fear-and-greed-index/', coinpaprika: 'https://coinpaprika.com', coincap: 'https://coincap.io',
  dexscreener: 'https://dexscreener.com', gdelt: 'https://www.gdeltproject.org',
};
function Sources() {
  const q = useStatus();
  const now = useNow();
  const client = useQueryClient();
  const [results, setResults] = useState<Record<string, { ok: boolean; message: string } | 'busy'>>({});
  const test = async (p: ProviderHealth) => {
    setResults((r) => ({ ...r, [p.name]: 'busy' }));
    const answer = await api<{ ok: boolean; message: string }>(`providers/${p.name}/test`, { method: 'POST' }).catch((e: Error) => ({ ok: false, message: e.message }));
    setResults((r) => ({ ...r, [p.name]: answer }));
    void client.invalidateQueries({ queryKey: ['status'] });
  };
  return (
    <Load query={q} rows={8}>
      {(s) => (
        <>
          {s.phone && !s.phone.live && (
            <Notice>
              {s.phone.blocked
                ? `The place where this page is shown does not allow it to contact price sources. It shows real market data that was saved on ${dateTime(s.phone.saved_at)}.`
                : `No source answers right now. The app shows real market data that was saved on ${dateTime(s.phone.saved_at)} and tries again by itself.`}
            </Notice>
          )}
          <p className={cx('mb-2 max-w-[70ch] text-sm text-soft', s.phone?.blocked && 'hidden')}>Free, public sources. When one fails, the next one takes over, and every value shows which source it came from.</p>
          <ul>
            {s.providers.map((p) => {
              const [word, tone] = STATE[p.state] ?? [p.state, 'text-soft'];
              const r = results[p.name];
              return (
                <li key={p.name} className="grid grid-cols-[1fr_auto] items-center gap-x-4 border-t border-line py-2 text-sm">
                  <div className="min-w-0">
                    <p>
                      {LINKS[p.name] ? (
                        <a href={LINKS[p.name]} target="_blank" rel="noreferrer noopener" className="font-semibold hover:text-brass">
                          {p.label}
                        </a>
                      ) : (
                        <strong>{p.label}</strong>
                      )}{' '}
                      <span className={cx('text-xs', tone)}>
                        {word}
                        {p.retry_in_s ? `, next try in ${span(p.retry_in_s)}` : ''}
                      </span>
                    </p>
                    <p className="dense text-xs text-soft">
                      {p.used_for}. {plural(p.calls_today, 'call')} today{p.per_day ? ` of ${p.per_day}` : ''}, at most {p.per_minute} a minute{p.latency_ms !== null ? `, ${p.latency_ms} ms` : ''}
                      {p.last_success ? `, last answer ${ago(p.last_success, now)}` : ''}
                      {p.has_key ? ', key saved' : ''}
                    </p>
                    {p.last_error && p.state !== 'ok' && <p className="text-xs break-words text-warn">{p.last_error}</p>}
                    {r && r !== 'busy' && <p className={cx('text-xs', r.ok ? 'text-ink' : 'text-bad')}>Test: {r.message}</p>}
                  </div>
                  {p.state !== 'needs_key' && (
                    <Button busy={r === 'busy'} onClick={() => void test(p)}>
                      Test
                    </Button>
                  )}
                </li>
              );
            })}
          </ul>
          <p className="mt-2 text-xs text-faint">
            {PHONE ? 'Stock prices and most news come with the app, because their sources do not answer to a phone directly. Data by Binance, Coinbase, Yahoo Finance,' : 'Keys are optional and never cost money. Put them in the file .env on the PC; docs/data-providers.md explains how. Data by'} CoinGecko, CoinPaprika, DexScreener, GeckoTerminal, alternative.me and GDELT. Charts by{' '}
            <a href="https://www.tradingview.com/" target="_blank" rel="noreferrer noopener" className="underline underline-offset-2">
              TradingView
            </a>{' '}
            Lightweight Charts.
          </p>
        </>
      )}
    </Load>
  );
}

const RATES: Record<string, [string, string]> = {
  market: ['Market tables', 'Crypto and stock overview'],
  news: ['News feeds', ''],
  scanner: ['Market scanner', 'A full scan uses many requests'],
  alerts: ['Alerts', ''],
  orders: ['Open paper orders', 'Only while an order waits'],
  equity: ['Paper account value', 'Points of the equity curve'],
  lab: ['Forecast lab', 'Scores forecasts that are due'],
};
function Refresh() {
  const q = useSettings();
  const save = useAction<Record<string, number>>((body) => api('settings/intervals', { method: 'PUT', body }), ['settings', 'status']);
  const steps = [15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200, 21600, 86400];
  return (
    <Load query={q}>
      {(s) => (
        <>
          {Object.entries(s.intervals).map(([k, v]) => (
            <div key={k} className="flex items-center justify-between gap-3 border-b border-line py-1.5 last:border-0">
              <label htmlFor={`rate-${k}`} className="text-sm">
                {RATES[k]?.[0] ?? k} <span className="block text-xs text-faint">{RATES[k]?.[1]}</span>
              </label>
              <select id={`rate-${k}`} className="field w-36" value={v.value} onChange={(e) => save.mutate({ [k]: Number(e.target.value) })}>
                {[...new Set([...steps.filter((x) => x >= v.min && x <= v.max), v.value])]
                  .sort((a, b) => a - b)
                  .map((x) => (
                    <option key={x} value={x}>
                      every {span(x)}
                      {x === v.default ? ' (standard)' : ''}
                    </option>
                  ))}
              </select>
            </div>
          ))}
          {save.error && <Notice tone="warn">{save.error.message}</Notice>}
          <p className="mt-2 text-xs text-faint">The limits of the free sources hold at any rate. A faster rate cannot exceed them.</p>
        </>
      )}
    </Load>
  );
}

function CopyLine({ text }: { text: string }) {
  const [done, setDone] = useState(false);
  return (
    <span className="mt-1 flex items-center gap-1 rounded-md bg-ground pl-3">
      <code className="min-w-0 flex-1 overflow-x-auto py-1.5 font-sans text-sm whitespace-nowrap select-all">{text}</code>
      <IconButton label="Copy" onClick={() => void navigator.clipboard?.writeText(text).then(() => (setDone(true), setTimeout(() => setDone(false), 1500)))}>
        {done ? <Check size={15} /> : <Copy size={15} />}
      </IconButton>
    </span>
  );
}

function LocalAi() {
  const q = useAiStatus();
  const save = useAction<{ enabled: boolean; model: string | null }, AiStatus>((body) => api('analyst/settings', { method: 'PUT', body }), ['ai', 'status']);
  return (
    <Load query={q}>
      {(s) => (
        <div className="space-y-3">
          <p className="max-w-[70ch] text-sm text-soft">The analyst works without a model. With Ollama, a language model on this PC adds a written interpretation. Nothing is sent to anyone, and every number the model writes is checked against the evidence.</p>
          <Switch label="Use a local model" checked={s.enabled} onChange={(enabled) => save.mutate({ enabled, model: s.model })} />
          {s.models.length > 0 ? (
            <Field label="Model" help={s.available ? 'Ready' : s.error}>
              {(f) => (
                <select {...f} className="field max-w-sm" value={s.model ?? ''} onChange={(e) => save.mutate({ enabled: s.enabled, model: e.target.value })}>
                  {s.models.map((m) => (
                    <option key={m.name} value={m.name}>
                      {m.name} ({[m.parameters, `${num(m.size_gb, 1)} GB`].filter(Boolean).join(', ')})
                    </option>
                  ))}
                </select>
              )}
            </Field>
          ) : (
            <div className="rounded-md border border-line p-3 text-sm">
              <p className="font-semibold">{s.error}</p>
              <ol className="mt-1 list-decimal space-y-1 pl-5 text-soft">
                <li>
                  Install Ollama from{' '}
                  <a href="https://ollama.com/download" target="_blank" rel="noreferrer noopener" className="underline underline-offset-2">
                    ollama.com
                  </a>
                  . It is free.
                </li>
                <li>
                  This PC has {num(s.memory_gb, 0)} GB of memory. A model that fits needs a download of {num(s.recommended.download_gb, 1)} GB:
                  <CopyLine text={`ollama pull ${s.recommended.model}`} />
                </li>
                <li>Come back here. The model appears by itself.</li>
              </ol>
              <Button className="mt-2" busy={q.isFetching} onClick={() => save.mutate({ enabled: s.enabled, model: null })}>
                Check again
              </Button>
            </div>
          )}
        </div>
      )}
    </Load>
  );
}

function Notifications() {
  const [on, setOn] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const problem = pushProblem();
  useEffect(() => void pushActive().then(setOn), []);
  const run = async (work: () => Promise<void>) => {
    setBusy(true);
    try {
      await work();
      setOn(await pushActive());
    } catch (e) {
      toast({ title: 'Notifications did not change', body: (e as Error).message, tone: 'bad' });
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="space-y-2">
      <p className="max-w-[70ch] text-sm text-soft">Alerts reach this device even when APEX AI is closed, as long as the PC is running. The message travels encrypted through the push service of your browser maker.</p>
      {problem && !on ? (
        <Notice>{problem}</Notice>
      ) : (
        <div className="flex gap-2">
          <Button tone={on ? 'normal' : 'primary'} busy={busy || on === null} onClick={() => void run(on ? pushOff : pushOn)}>
            {on ? 'Switch off on this device' : 'Switch on for this device'}
          </Button>
          {on && (
            <Button
              onClick={() =>
                void api<{ delivered: number }>('push/test', { method: 'POST' })
                  .then((r) => toast({ title: r.delivered ? 'Test sent' : 'The push service did not accept the message', tone: r.delivered ? 'info' : 'bad' }))
                  .catch((e: Error) => toast({ title: e.message, tone: 'bad' }))
              }
            >
              Send a test
            </Button>
          )}
        </div>
      )}
    </div>
  );
}

interface Code {
  code: string;
  expires_at: number;
  links: { url: string; qr: string }[];
  ca: { url: string; qr: string; fingerprint: string } | null;
  ready: boolean;
}
const Step = ({ title, qr, url, children }: { title: string; qr: string; url: string; children: ReactNode }) => (
  <li className="flex flex-wrap gap-4">
    <span className="block size-40 shrink-0 overflow-hidden rounded-md [&>svg]:size-full" dangerouslySetInnerHTML={{ __html: qr }} />
    <div className="min-w-60 flex-1 space-y-2 text-sm text-soft">
      <h3 className="text-sm text-ink">{title}</h3>
      {children}
      <p className="text-xs break-all">{url}</p>
    </div>
  </li>
);
function Devices() {
  const me = useQuery<{ local: boolean; device: string | null }>({ queryKey: ['me'], queryFn: () => api('access/me'), staleTime: Infinity });
  const devices = useDevices();
  const now = useNow();
  const [code, setCode] = useState<Code | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [confirm, dialog] = useConfirm();
  const revoke = useAction<number>((id) => api(`access/devices/${id}`, { method: 'DELETE' }), ['devices', 'me']);
  const left = code ? code.expires_at - now : 0;
  // A new device in the list means that the code was used.
  const used = !!code && !!devices.data?.some((d) => d.created_at > code.expires_at - 300);
  return (
    <div className="space-y-3">
      <p className="max-w-[70ch] text-sm text-soft">Your iPhone reaches APEX AI through your own Wi-Fi. Each device is paired once with a code and can be removed at any time.</p>
      <Load query={devices} rows={2}>
        {(rows) =>
          rows.length ? (
            <ul>
              {rows.map((d: Device) => (
                <li key={d.id} className="flex items-center gap-3 border-t border-line py-1.5 text-sm">
                  <Smartphone size={16} aria-hidden className="text-soft" />
                  <span className="flex-1">
                    {d.name}
                    <span className="block text-xs text-faint">
                      last seen {ago(d.last_seen_at, now)}, paired until {date(d.expires_at)}
                    </span>
                  </span>
                  <IconButton label={`Remove ${d.name}`} onClick={() => confirm({ title: `Remove ${d.name}?`, text: 'It loses access at once and has to be paired again.', action: 'Remove device', run: () => revoke.mutate(d.id) })}>
                    <Trash2 size={15} />
                  </IconButton>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm">No device is paired.</p>
          )
        }
      </Load>
      {me.data?.local ? (
        <>
          <Button tone="primary" onClick={() => void api<Code>('access/code', { method: 'POST' }).then((c) => (setCode(c), setError(null))).catch(setError)}>
            {code ? 'Create another code' : 'Pair a device'}
          </Button>
          {error && <Failure error={error} />}
          {code && used && <Notice>The device is paired. The code is used up.</Notice>}
          {code && !used && left > 0 && (
            <div className="rounded-md border border-edge p-3">
              <p className="wide text-xl font-semibold tracking-wider select-all">{code.code}</p>
              <p className="text-xs text-soft">Valid for another {span(left)}. It works once.</p>
              {!code.ready && <Notice tone="warn">The server only listens on this PC. Close its window, start it with start-iphone.bat, and create a new code.</Notice>}
              <ol className="mt-3 space-y-5">
                {code.ca && (
                  <Step title="Only the first time: let the iPhone trust this PC" qr={code.ca.qr} url={code.ca.url}>
                    <p>Scan this with the camera and open the page in Safari. Safari warns, because it does not know this PC yet. Choose Show Details, then visit this website, and allow the download.</p>
                    <p>Then open Settings on the iPhone: Profile Downloaded, Install. After that: General, About, Certificate Trust Settings, and switch on APEX AI.</p>
                    <p>
                      Before you install it, open More Details and compare the SHA-256 fingerprint:
                      <span className="dense mt-1 block text-xs break-all text-ink">{code.ca.fingerprint}</span>
                    </p>
                  </Step>
                )}
                {code.links.slice(0, 1).map((l) => (
                  <Step key={l.url} title="Pair the iPhone" qr={l.qr} url={l.url.replace(/\/pair#.*/, '')}>
                    <p>Scan this with the camera. The code is filled in for you. The iPhone must be in the same network as this PC.</p>
                    <p>Then add APEX AI to the Home Screen in Safari: Share, Add to Home Screen.</p>
                  </Step>
                ))}
              </ol>
              {code.links.length > 1 && (
                <details className="mt-4">
                  <summary className="cursor-pointer text-sm text-soft hover:text-ink">Other addresses of this PC</summary>
                  <ul className="mt-3 flex flex-wrap gap-4">
                    {code.links.slice(1).map((l) => (
                      <li key={l.url} className="w-40">
                        <span className="block size-40 overflow-hidden rounded-md [&>svg]:size-full" dangerouslySetInnerHTML={{ __html: l.qr }} />
                        <span className="mt-1 block text-xs break-all text-soft">{l.url.replace(/\/pair#.*/, '')}</span>
                      </li>
                    ))}
                  </ul>
                  <p className="mt-2 text-xs text-faint">The address that ends in .local stays the same when the router gives this PC a new number.</p>
                </details>
              )}
              <p className="mt-3 text-xs text-faint">docs/iphone-access.md has every step in detail, and a way to connect from outside your home.</p>
            </div>
          )}
          {code && !used && left <= 0 && <p className="text-sm text-soft">The code has expired.</p>}
        </>
      ) : (
        <Notice>You are using a paired device{me.data?.device ? ` (${me.data.device})` : ''}. New devices are added on the PC.</Notice>
      )}
      {dialog}
    </div>
  );
}

function PaperRules() {
  const q = usePaperConfig();
  const [draft, setDraft] = useState<Partial<Record<keyof PaperConfig, string>>>({});
  const save = useAction<PaperConfig>((body) => api('paper/config', { method: 'PUT', body }), ['paper']);
  const fields: [keyof PaperConfig, string, number][] = [
    ['starting_cash', 'Starting cash, USD', 1],
    ['fee_crypto_bps', 'Crypto fee, %', 100],
    ['fee_stock_bps', 'Stock fee, %', 100],
    ['fee_dex_bps', 'DEX fee, %', 100],
    ['slippage_bps', 'Slippage, %', 100],
  ];
  return (
    <Load query={q}>
      {(c) => (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const next = { ...c } as unknown as Record<string, number | boolean>;
            for (const [k, , scale] of fields) if (draft[k] !== undefined) next[k] = Number(draft[k]) * scale;
            save.mutate(next as unknown as PaperConfig, { onSuccess: () => setDraft({}) });
          }}
        >
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
            {fields.map(([k, label, scale]) => (
              <Field key={k} label={label}>
                {(f) => <input {...f} type="number" step="any" min={0} required className="field" value={draft[k] ?? String(Number(c[k]) / scale)} onChange={(e) => setDraft({ ...draft, [k]: e.target.value })} />}
              </Field>
            ))}
          </div>
          <Switch label="Large orders move the price" help="Adds slippage when an order is large compared with the trading volume or the pool." checked={c.size_impact} onChange={(size_impact) => save.mutate({ ...c, size_impact })} />
          {save.error && <Notice tone="warn">{save.error.message}</Notice>}
          <div className="mt-2 flex items-center gap-3">
            <Button type="submit" busy={save.isPending} disabled={!Object.keys(draft).length}>
              Save
            </Button>
            <p className="text-xs text-faint">New fees apply to later trades. The starting cash applies when you start a new account.</p>
          </div>
        </form>
      )}
    </Load>
  );
}

function Feeds() {
  const q = useFeeds();
  const [form, setForm] = useState({ name: '', url: '', category: 'crypto' });
  const save = useAction<Feed[]>(
    (feeds) => api('news/feeds', { method: 'PUT', body: { off: feeds.filter((f) => !f.enabled).map((f) => (PHONE ? f.name : f.url)), extra: feeds.filter((f) => f.custom).map(({ name, url, category }) => ({ name, url, category })) } }),
    ['feeds'],
  );
  return (
    <Load query={q}>
      {(feeds) => (
        <>
          <ul className="gap-x-8 md:columns-2">
            {feeds.map((f) => (
              <li key={f.url} className="flex break-inside-avoid items-center gap-1 border-b border-line">
                <div className="flex-1">
                  <Switch label={f.name} help={<span className={f.error ? 'text-warn' : ''}>{f.category}{f.error ? `: ${f.error}` : f.stories ? `, ${f.stories} stories` : ''}</span>} checked={f.enabled} onChange={(enabled) => save.mutate(feeds.map((x) => (x.url === f.url ? { ...x, enabled } : x)))} />
                </div>
                {f.custom && (
                  <IconButton label={`Remove ${f.name}`} onClick={() => save.mutate(feeds.filter((x) => x.url !== f.url))}>
                    <Trash2 size={14} />
                  </IconButton>
                )}
              </li>
            ))}
          </ul>
          <form
            className={cx('mt-3 grid items-end gap-2 md:grid-cols-[1fr_2fr_auto_auto]', PHONE && 'hidden')}
            onSubmit={(e) => {
              e.preventDefault();
              save.mutate([...feeds, { ...form, enabled: true, custom: true } as Feed], { onSuccess: () => setForm({ ...form, name: '', url: '' }) });
            }}
          >
            <Field label="Name of a new feed">{(f) => <input {...f} required maxLength={60} className="field" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />}</Field>
            <Field label="RSS or Atom address">{(f) => <input {...f} required type="url" placeholder="https://" className="field" value={form.url} onChange={(e) => setForm({ ...form, url: e.target.value })} />}</Field>
            <Field label="Category">
              {(f) => (
                <select {...f} className="field" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                  {['crypto', 'stocks', 'economy', 'companies'].map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              )}
            </Field>
            <Button type="submit" busy={save.isPending}>
              Add feed
            </Button>
          </form>
          {save.error && <Notice tone="warn">{save.error.message}</Notice>}
        </>
      )}
    </Load>
  );
}

function DataSection() {
  const local = useStatus().data?.local;
  const files = [['fills', 'Paper trades'], ['orders', 'Paper orders'], ['equity', 'Account value'], ['predictions', 'Forecasts'], ['alerts', 'Fired alerts'], ['watchlists', 'Watchlists']];
  return (
    <div className="space-y-4">
      <div>
        <h3 className="text-sm">Backup</h3>
        <p className="mb-2 max-w-[70ch] text-sm text-soft">APEX AI saves a copy of its database every day in data/backups and keeps the last seven. To restore one, stop the app and copy the file over data/apex.db.</p>
        {local ? (
          <a href="/api/backup" download className="inline-flex min-h-8 items-center gap-1.5 rounded-md border border-edge bg-raised px-3 text-sm hover:bg-hover">
            <Download size={14} aria-hidden /> Download a backup now
          </a>
        ) : (
          <Notice>Backups can be downloaded on the PC only.</Notice>
        )}
      </div>
      <div>
        <h3 className="mb-1 text-sm">Export</h3>
        <ul className="grid gap-x-8 md:grid-cols-2">
          {files.map(([k, label]) => (
            <li key={k} className="flex items-center justify-between border-b border-line py-1 text-sm">
              {label}
              <span className="flex gap-3">
                <a href={`/api/export/${k}`} download className="text-soft underline underline-offset-2 hover:text-ink">
                  CSV
                </a>
                <a href={`/api/export/${k}?format=json`} download className="text-soft underline underline-offset-2 hover:text-ink">
                  JSON
                </a>
              </span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function About() {
  const s = useStatus().data;
  return (
    <p className="px-1 py-2 text-xs text-faint">
      APEX AI {s?.version}. {!PHONE && `Data mode: ${s?.mode ?? '–'}.`} A research tool for private use: no investment advice, no real trades, no connection to exchanges or wallets.
    </p>
  );
}
