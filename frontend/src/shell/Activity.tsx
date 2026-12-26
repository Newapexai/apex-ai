import { ChevronDown, ChevronUp } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useAlerts, usePaperHistory, usePortfolio, useStatus } from '@/api/hooks';
import { Load } from '@/components/data';
import { cx, IconButton, Segmented } from '@/components/ui';
import { ago, dateTime, money, plural, price, quantity, span } from '@/lib/format';
import { useNow, useUi } from '@/lib/ui-settings';

type Tab = 'alerts' | 'orders' | 'jobs';

/** The strip along the bottom: what the app did on its own, and what still waits. */
export function Activity() {
  const { ui, change } = useUi();
  const [tab, setTab] = useState<Tab>('alerts');
  const alerts = useAlerts();
  const portfolio = usePortfolio();
  const status = useStatus();
  const now = useNow();
  const last = alerts.data?.events[0];
  const open = ui.activity_open;
  const jobs = status.data?.jobs ?? [];
  const failed = jobs.filter((j) => j.last_error);
  return (
    <section aria-label="Activity" className="border-t border-line bg-panel">
      <div className="flex h-8 items-center gap-4 pr-1 pl-3 text-xs text-soft">
        {open ? (
          <Segmented label="Activity" value={tab} onChange={setTab} options={[['alerts', 'Alerts'], ['orders', 'Orders'], ['jobs', 'Background jobs']]} className="-my-1" />
        ) : (
          <>
            <span className="min-w-0 truncate">{last ? <Link to={last.link} className="hover:text-ink">{`${last.title}, ${ago(last.ts, now)}`}</Link> : 'No alerts yet'}</span>
            <span className="max-lg:hidden">{portfolio.data?.open_orders.length ? `${plural(portfolio.data.open_orders.length, 'paper order')} waiting` : 'No paper orders waiting'}</span>
            <span className={cx('max-xl:hidden', failed.length > 0 && 'text-warn')}>{failed.length ? `${failed.map((j) => j.label).join(', ')} failed` : 'Background jobs OK'}</span>
          </>
        )}
        <IconButton label={open ? 'Collapse activity' : 'Expand activity'} aria-expanded={open} onClick={() => change({ activity_open: !open })} className="ml-auto h-7">
          {open ? <ChevronDown size={16} /> : <ChevronUp size={16} />}
        </IconButton>
      </div>
      {open && (
        <div className="dense h-40 overflow-y-auto border-t border-line px-3 py-1 text-sm">
          {tab === 'alerts' && (
            <Load query={alerts}>
              {(d) =>
                d.events.length ? (
                  <ul>
                    {d.events.map((e) => (
                      <li key={e.id} className="flex gap-3 py-0.5">
                        <time className="w-24 shrink-0 text-faint">{dateTime(e.ts)}</time>
                        <Link to={e.link} className={cx('shrink-0 hover:text-brass', !e.read && 'font-semibold')}>
                          {e.title}
                        </Link>
                        <span className="truncate text-soft">{e.body}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="py-2 text-soft">Nothing has fired yet. Create an alert from any asset page with the bell.</p>
                )
              }
            </Load>
          )}
          {tab === 'orders' && <Orders />}
          {tab === 'jobs' && (
            <table className="w-full max-w-4xl text-left">
              <tbody>
                {jobs.map((j) => (
                  <tr key={j.name}>
                    <td className="py-0.5 pr-4">{j.label}</td>
                    <td className="pr-4 text-soft">every {span(j.interval_s)}</td>
                    <td className="pr-4 text-soft">{j.last_ok ? `last done ${ago(j.last_ok, now)}` : 'not finished yet'}</td>
                    <td className="text-warn">{j.last_error}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </section>
  );
}

function Orders() {
  const history = usePaperHistory();
  return (
    <Load query={history}>
      {(h) =>
        h.orders.length ? (
          <ul>
            {h.orders.slice(0, 50).map((o) => (
              <li key={o.id} className="flex gap-3 py-0.5">
                <time className="w-24 shrink-0 text-faint">{dateTime(o.created_at)}</time>
                <span>
                  {o.side === 'buy' ? 'Buy' : 'Sell'} {quantity(o.quantity)} {o.symbol} {o.type === 'limit' && `at ${price(Number(o.limit_price))}`}
                </span>
                <span className="text-soft">{o.status}</span>
                <span className="truncate text-faint">{o.note}</span>
              </li>
            ))}
            {h.fills.length > 0 && <li className="pt-1 text-soft">Fees so far: {money(h.fills.reduce((a, f) => a + Number(f.fee), 0))}</li>}
          </ul>
        ) : (
          <p className="py-2 text-soft">No simulated orders yet.</p>
        )
      }
    </Load>
  );
}
