import { ArrowDown, ArrowUp, Bell, Pencil, Plus, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { api, enc } from '@/api/client';
import { useAction, useAlerts, useCorrelation, useQuotes, useWatchlists } from '@/api/hooks';
import type { Alert, Watchlist } from '@/api/types';
import { AlertButton, AssetName, TradeButton, useAssetActions } from '@/components/assets';
import { CorrelationTable } from '@/components/Correlation';
import { Change, Empty, Freshness, kindOf, Load, Page, Panel, Price } from '@/components/data';
import { AssetSearch } from '@/components/SearchDialog';
import { Button, cx, Dialog, Field, IconButton, Switch, useConfirm } from '@/components/ui';
import { ago, dateTime, num, price } from '@/lib/format';
import { useNow } from '@/lib/ui-settings';
import { Link } from 'react-router-dom';

export default function Watchlists() {
  const lists = useWatchlists();
  const [picked, setPicked] = useState<number | null>(null);
  const [naming, setNaming] = useState<'new' | 'rename' | null>(null);
  const [confirm, dialog] = useConfirm();
  const { hash } = useLocation();
  const current = lists.data?.find((l) => l.id === picked) ?? lists.data?.[0];
  const remove = useAction<number>((id) => api(`watchlists/${id}`, { method: 'DELETE' }), ['watchlists']);
  useEffect(() => {
    if (hash === '#alerts') document.getElementById('alerts')?.scrollIntoView();
  }, [hash, lists.data]);
  return (
    <Page title="Watchlists and alerts" intro="Lists of assets with current prices, and conditions that notify you once they become true.">
      <div className="grid items-start gap-3 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="min-w-0 space-y-3">
          <Load query={lists}>
            {(all) => (
              <Panel flush>
                <div className="flex items-center gap-1 border-b border-line px-2 py-1.5">
                  <div role="tablist" aria-label="Watchlists" className="flex min-w-0 flex-1 gap-1 overflow-x-auto">
                    {all.map((l) => (
                      <button key={l.id} type="button" role="tab" aria-selected={l.id === current?.id} onClick={() => setPicked(l.id)} className={cx('h-8 shrink-0 rounded-md px-3 text-sm pointer-coarse:h-11', l.id === current?.id ? 'bg-raised font-semibold' : 'text-soft hover:bg-hover')}>
                        {l.name} <span className="dense text-xs text-faint">{l.items.length}</span>
                      </button>
                    ))}
                  </div>
                  <IconButton label="New list" onClick={() => setNaming('new')}>
                    <Plus size={16} />
                  </IconButton>
                  {current && (
                    <IconButton label={`Rename ${current.name}`} onClick={() => setNaming('rename')}>
                      <Pencil size={14} />
                    </IconButton>
                  )}
                  {current && !current.is_favorites && (
                    <IconButton label={`Delete ${current.name}`} onClick={() => confirm({ title: `Delete “${current.name}”?`, text: `The list with ${current.items.length} assets is deleted. Alerts and positions stay.`, action: 'Delete list', run: () => remove.mutate(current.id) })}>
                      <Trash2 size={14} />
                    </IconButton>
                  )}
                </div>
                {current && <List list={current} />}
              </Panel>
            )}
          </Load>
          {current && current.items.length > 1 && <Together list={current} />}
        </div>
        <AlertsPanel />
      </div>
      {naming && <NameDialog list={naming === 'rename' ? current : undefined} onClose={() => setNaming(null)} onDone={(all) => naming === 'new' && setPicked(Math.max(...all.map((l) => l.id)))} />}
      {dialog}
    </Page>
  );
}

function NameDialog({ list, onClose, onDone }: { list?: Watchlist; onClose: () => void; onDone: (all: Watchlist[]) => void }) {
  const [name, setName] = useState(list?.name ?? '');
  const save = useAction<string, Watchlist[]>((n) => api(list ? `watchlists/${list.id}` : 'watchlists', { method: list ? 'PATCH' : 'POST', body: { name: n } }), ['watchlists']);
  return (
    <Dialog title={list ? 'Rename list' : 'New list'} onClose={onClose}>
      <form className="space-y-4" onSubmit={(e) => (e.preventDefault(), save.mutate(name.trim(), { onSuccess: (all) => (onDone(all), onClose()) }))}>
        <Field label="Name" error={save.error?.message}>
          {(f) => <input {...f} autoFocus required maxLength={60} className="field" value={name} onChange={(e) => setName(e.target.value)} />}
        </Field>
        <Button type="submit" tone="primary" className="w-full" busy={save.isPending} disabled={!name.trim()}>
          Save
        </Button>
      </form>
    </Dialog>
  );
}

function List({ list }: { list: Watchlist }) {
  const quotes = useQuotes(list.items.map((i) => i.asset_id));
  const add = useAction<string>((id) => api(`watchlists/${list.id}/items/${enc(id)}`, { method: 'PUT' }), ['watchlists']);
  const remove = useAction<string>((id) => api(`watchlists/${list.id}/items/${enc(id)}`, { method: 'DELETE' }), ['watchlists']);
  const order = useAction<string[]>((asset_ids) => api(`watchlists/${list.id}/order`, { method: 'PUT', body: { asset_ids } }), ['watchlists']);
  const move = (i: number, by: number) => {
    const ids = list.items.map((x) => x.asset_id);
    const [x] = ids.splice(i, 1);
    ids.splice(i + by, 0, x!);
    order.mutate(ids);
  };
  return (
    <>
      <div className="px-(--pad) py-2">
        <AssetSearch placeholder={`Add to ${list.name}`} onPick={(a) => add.mutate(a.id)} />
        {add.error && <p className="mt-1 text-xs text-warn">{add.error.message}</p>}
      </div>
      {list.items.length ? (
        <ul>
          {list.items.map((i, n) => {
            const q = quotes.data?.[i.asset_id];
            const failed = q && 'error' in q ? q.error : null;
            const quote = q && !('error' in q) ? q : null;
            return (
              <li key={i.asset_id} className="group relative flex items-center gap-2 border-t border-line px-(--pad) py-1.5 hover:bg-hover">
                <span className="dense min-w-0 flex-1 text-sm">
                  <AssetName id={i.asset_id} symbol={i.symbol} name={i.name} stacked />
                </span>
                <span className="dense text-right text-sm">
                  {failed ? (
                    <span className="text-xs text-warn" title={failed}>
                      no price
                    </span>
                  ) : (
                    <>
                      <Price value={quote?.price} points={kindOf(i.asset_id) === 'index'} className="block" />
                      <Change value={quote?.change_pct} className="text-xs" />
                    </>
                  )}
                </span>
                <Freshness of={quote?.provenance} compact className="w-24 justify-end max-md:hidden" />
                <span className="flex">
                  <span className="flex max-md:hidden">
                    <IconButton label={`Move ${i.symbol} up`} disabled={n === 0} onClick={() => move(n, -1)} className="relative z-10">
                      <ArrowUp size={14} />
                    </IconButton>
                    <IconButton label={`Move ${i.symbol} down`} disabled={n === list.items.length - 1} onClick={() => move(n, 1)} className="relative z-10">
                      <ArrowDown size={14} />
                    </IconButton>
                    <AlertButton asset={{ id: i.asset_id, symbol: i.symbol, name: i.name, kind: kindOf(i.asset_id) }} current={quote?.price} />
                    {kindOf(i.asset_id) !== 'index' && <TradeButton id={i.asset_id} symbol={i.symbol} />}
                  </span>
                  <IconButton label={`Remove ${i.symbol} from ${list.name}`} onClick={() => remove.mutate(i.asset_id)} className="relative z-10">
                    <Trash2 size={14} />
                  </IconButton>
                </span>
              </li>
            );
          })}
        </ul>
      ) : (
        <div className="px-(--pad) pb-3">
          <Empty title="This list is empty">Search above, or press the star on any asset for Favourites.</Empty>
        </div>
      )}
    </>
  );
}

function Together({ list }: { list: Watchlist }) {
  const ids = list.items.filter((i) => kindOf(i.asset_id) !== 'dex').slice(0, 8).map((i) => i.asset_id);
  const q = useCorrelation(ids, 90);
  if (ids.length < 2) return null;
  return (
    <Panel title="How these move together, 90 days">
      <Load query={q}>{(d) => <CorrelationTable {...d} />}</Load>
    </Panel>
  );
}

function describe(a: Alert): string {
  const t = a.threshold;
  switch (a.kind) {
    case 'price_above':
      return `price rises to ${price(t)}`;
    case 'price_below':
      return `price falls to ${price(t)}`;
    case 'change_24h':
      return `moves ${num(t, 1)}% or more in 24 h`;
    case 'volume_ratio':
      return `volume reaches ${num(t, 1)} times its average`;
    case 'volatility':
      return `daily range reaches ${num(t, 1)}%`;
    case 'news':
      return a.keyword ? `news with “${a.keyword}”` : 'any news';
    case 'scanner_score':
      return `scanner score of ${num(t, 0)} or more`;
  }
}

function AlertsPanel() {
  const q = useAlerts();
  const { alert } = useAssetActions();
  const now = useNow();
  const toggle = useAction<Alert>((a) => api(`alerts/${a.id}`, { method: 'PATCH', body: { enabled: !a.enabled } }), ['alerts']);
  const remove = useAction<number>((id) => api(`alerts/${id}`, { method: 'DELETE' }), ['alerts']);
  const read = useAction<void>(() => api('alerts/read', { method: 'POST' }), ['alerts', 'status']);
  return (
    <div id="alerts" className="min-w-0 space-y-3">
      <Panel
        title="Alerts"
        aside={
          <Button icon={<Bell size={14} />} onClick={() => alert()}>
            New alert
          </Button>
        }
        footer="Checked every minute while APEX AI runs. Old prices never trigger an alert."
      >
        <Load query={q}>
          {(d) =>
            d.alerts.length ? (
              <ul>
                {d.alerts.map((a) => (
                  <li key={a.id} className="flex items-center gap-3 border-b border-line last:border-0">
                    <div className="min-w-0 flex-1">
                      <Switch
                        label={`${a.symbol ?? (a.keyword ? 'All assets' : 'Any asset')}: ${describe(a)}`}
                        help={`${a.repeat ? 'Repeats' : 'Once'}${a.last_fired_at ? `, last fired ${ago(a.last_fired_at, now)}` : ''}${a.enabled ? '' : ', off'}`}
                        checked={!!a.enabled}
                        onChange={() => toggle.mutate(a)}
                      />
                    </div>
                    <IconButton label="Delete alert" onClick={() => remove.mutate(a.id)}>
                      <Trash2 size={14} />
                    </IconButton>
                  </li>
                ))}
              </ul>
            ) : (
              <Empty title="No alerts yet">Get notified about a price, a large move, unusual volume, news or a high scanner score.</Empty>
            )
          }
        </Load>
      </Panel>
      <Panel
        title="Fired"
        aside={
          !!q.data?.unread && (
            <Button tone="quiet" onClick={() => read.mutate()}>
              Mark all as read
            </Button>
          )
        }
      >
        <Load query={q}>
          {(d) =>
            d.events.length ? (
              <ul>
                {d.events.slice(0, 40).map((e) => (
                  <li key={e.id} className="border-b border-line py-1.5 text-sm last:border-0">
                    <div className="flex justify-between gap-3">
                      <Link to={e.link} className={cx('hover:text-brass', !e.read && 'font-semibold')}>
                        {e.title}
                      </Link>
                      <time className="dense shrink-0 text-xs text-faint">{dateTime(e.ts)}</time>
                    </div>
                    <p className="text-xs text-soft">{e.body}</p>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-soft">Nothing has fired yet.</p>
            )
          }
        </Load>
      </Panel>
    </div>
  );
}
