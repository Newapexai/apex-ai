import { ChevronLeft, Ellipsis, MessageSquareText, PanelLeft, PanelRight, Search, X } from 'lucide-react';
import { Suspense, useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { useStatus } from '@/api/hooks';
import { AnalystChat } from '@/components/Analyst';
import { assetPath } from '@/components/assets';
import { Loading } from '@/components/data';
import { SearchDialog } from '@/components/SearchDialog';
import { cx, Dialog, IconButton } from '@/components/ui';
import { closedWhy, dateTime, time, until } from '@/lib/format';
import { PHONE } from '@/lib/phone';
import { useMedia, useNow, usePhone, useUi } from '@/lib/ui-settings';
import { Activity } from './Activity';
import { place, PLACES, type Place } from './nav';

export function Mark({ size = 20 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden className="shrink-0 text-brass">
      <path d="M12 2.5 22 21h-5.2L12 11.6 7.2 21H2z" fill="currentColor" />
      <path d="M9.6 21 12 16.4 14.4 21z" fill="currentColor" opacity=".45" />
    </svg>
  );
}

function Banner() {
  const status = useStatus().data;
  if (status?.phone && !status.phone.live)
    return (
      <p role="note" className="shrink-0 border-b border-line bg-raised px-3 py-1 text-center text-xs text-soft">
        <strong className="font-semibold text-ink">Not live.</strong> Real market data, saved {dateTime(status.phone.saved_at)}
      </p>
    );
  if (!status?.synthetic) return null;
  return (
    <p role="note" className="shrink-0 bg-brass px-3 py-1 text-center text-xs font-semibold text-on-brass">
      Simulated data. Every price, story and token here is synthetic.
    </p>
  );
}

/** Connection to the server, market hours and data sources in one line. */
function Connection({ connected, compact }: { connected: boolean; compact?: boolean }) {
  const query = useStatus();
  const now = useNow();
  const s = query.data;
  const failing = s?.providers.filter((p) => p.state === 'down' || p.state === 'degraded') ?? [];
  const working = s?.providers.filter((p) => p.state === 'ok') ?? [];
  const lost = !connected || (query.error && !s);
  const saved = s?.phone && !s.phone.live;
  const text = saved ? 'Saved data, not live' : lost ? 'Server not connected' : !s ? 'Connecting' : !s.online ? 'No data source answers' : failing.length ? `${failing.length} of ${working.length + failing.length} sources failing` : 'Data sources OK';
  return (
    <div className="dense flex items-center gap-4 text-xs text-soft">
      {s && !compact && (
        <span title={s.market.reason}>
          US market {s.market.open ? `open, closes ${time(s.market.closes_at)}` : `closed (${closedWhy(s.market.reason)}), opens ${until(s.market.next_open, now)}`}
        </span>
      )}
      <Link to="/settings#sources" className={cx('flex items-center gap-1.5 hover:text-ink', (lost || s?.online === false) && 'font-semibold text-bad', !lost && failing.length > 0 && s?.online && 'text-warn')}>
        <span aria-hidden className={cx('size-1.5 rounded-full', lost || s?.online === false ? 'bg-bad' : failing.length ? 'bg-warn' : 'bg-brass')} />
        {text}
      </Link>
    </div>
  );
}

function NavItem({ p, open, badge }: { p: Place; open: boolean; badge?: number }) {
  return (
    <NavLink
      to={p.to}
      end={p.to === '/'}
      title={open ? undefined : p.label}
      className={({ isActive }) =>
        cx('relative flex h-9 items-center gap-3 rounded-md px-2.5 text-sm transition-colors', isActive ? 'bg-raised font-semibold text-ink' : 'text-soft hover:bg-hover hover:text-ink')
      }
    >
      {({ isActive }) => (
        <>
          <p.icon size={17} aria-hidden className={cx('shrink-0', isActive && 'text-brass')} />
          <span className={open ? 'truncate' : 'sr-only'}>{p.label}</span>
          {!!badge && (
            <span className={cx('dense rounded-full bg-brass px-1.5 text-2xs font-semibold text-on-brass', open ? 'ml-auto' : 'absolute top-0.5 right-0.5')}>
              {badge}
              <span className="sr-only"> unread alerts</span>
            </span>
          )}
        </>
      )}
    </NavLink>
  );
}

function Desktop({ connected, onSearch }: { connected: boolean; onSearch: () => void }) {
  const { ui, change } = useUi();
  const roomy = useMedia('(min-width: 64rem)');
  const { pathname } = useLocation();
  const unread = useStatus().data?.unread_alerts;
  const nav = ui.nav_open && roomy;
  // The analyst page shows the same conversation in full width.
  const side = ui.analyst_open && pathname !== '/analyst';
  return (
    <div className="grid h-dvh grid-cols-[minmax(0,1fr)] grid-rows-[auto_auto_minmax(0,1fr)_auto]">
      <Banner />
      <header className="flex h-11 items-center gap-3 border-b border-line bg-panel pr-2 pl-2">
        <IconButton label={nav ? 'Collapse navigation' : 'Expand navigation'} aria-expanded={nav} onClick={() => change({ nav_open: !ui.nav_open })}>
          <PanelLeft size={17} />
        </IconButton>
        <Link to="/" className="wide flex items-center gap-2 text-sm font-bold">
          <Mark size={17} /> APEX AI
        </Link>
        <button type="button" onClick={onSearch} className="ml-2 flex h-8 w-full max-w-sm items-center gap-2 rounded-md border border-line bg-ground px-2.5 text-sm text-faint hover:border-edge hover:text-soft">
          <Search size={15} aria-hidden /> Search assets
          <kbd className="ml-auto font-sans text-2xs">Ctrl K</kbd>
        </button>
        <div className="ml-auto max-lg:hidden">
          <Connection connected={connected} />
        </div>
        <IconButton label={ui.analyst_open ? 'Close the analyst' : 'Open the analyst'} aria-expanded={side} active={side} onClick={() => change({ analyst_open: !ui.analyst_open })} className="max-lg:ml-auto">
          <PanelRight size={17} />
        </IconButton>
      </header>
      <div className="flex min-h-0">
        <nav aria-label="Main" className={cx('flex shrink-0 flex-col gap-0.5 overflow-y-auto border-r border-line bg-panel p-1.5 transition-[width]', nav ? 'w-44' : 'w-13')}>
          {PLACES.map((p) => (
            <NavItem key={p.to} p={p} open={nav} badge={p.to === '/watchlists' ? unread : 0} />
          ))}
        </nav>
        <main className="relative min-w-0 flex-1 overflow-y-auto" id="main">
          <Suspense fallback={<Loading className="p-6" />}>
            <Outlet />
          </Suspense>
        </main>
        {side && (
          <aside aria-label="Analyst" className="flex w-84 shrink-0 flex-col border-l border-line bg-panel max-lg:absolute max-lg:top-11 max-lg:right-0 max-lg:bottom-8 max-lg:z-30 max-lg:shadow-2xl max-lg:shadow-black">
            <header className="flex items-center justify-between py-1 pr-1 pl-(--pad)">
              <h2 className="text-sm">Analyst</h2>
              <IconButton label="Close the analyst" onClick={() => change({ analyst_open: false })}>
                <X size={16} />
              </IconButton>
            </header>
            <AnalystChat className="flex-1" />
          </aside>
        )}
      </div>
      <Activity />
    </div>
  );
}

const TABS = [
  { ...place('/'), label: 'Home' },
  { ...place('/crypto'), label: 'Markets' },
  place('/scanner'),
  { ...place('/paper'), label: 'Paper' },
];

/** Pages that the Markets tab leads to. */
const isMarket = (path: string) => /^\/(crypto|stocks|memes|asset)(\/|$)/.test(path);

function Mobile({ connected, onSearch }: { connected: boolean; onSearch: () => void }) {
  const [more, setMore] = useState(false);
  const go = useNavigate();
  const { pathname } = useLocation();
  const unread = useStatus().data?.unread_alerts;
  useEffect(() => {
    setMore(false);
    document.getElementById('main')?.scrollTo(0, 0);
  }, [pathname]);
  const inTabs = TABS.some((t) => (t.to === '/' ? pathname === '/' : pathname.startsWith(t.to))) || isMarket(pathname);
  return (
    <div className="flex h-dvh flex-col pt-[env(safe-area-inset-top)] pr-[env(safe-area-inset-right)] pl-[env(safe-area-inset-left)]">
      <Banner />
      <header className="flex h-12 shrink-0 items-center gap-2 border-b border-line bg-panel pr-1 pl-3">
        {PHONE && !TABS.some((t) => t.to === pathname) && (
          <IconButton label="Back" onClick={() => void go(-1)} className="-ml-2">
            <ChevronLeft size={21} />
          </IconButton>
        )}
        <Link to="/" aria-label="APEX AI, dashboard" className="wide flex items-center gap-2 text-sm font-bold">
          <Mark size={17} /> APEX AI
        </Link>
        <div className="ml-auto">{!connected && <span className="text-xs font-semibold text-bad">Offline</span>}</div>
        <IconButton label="Search" onClick={onSearch}>
          <Search size={19} />
        </IconButton>
        <Link to="/analyst" aria-label="Analyst" className={cx('flex size-11 items-center justify-center', pathname === '/analyst' ? 'text-brass' : 'text-soft')}>
          <MessageSquareText size={19} />
        </Link>
      </header>
      <main id="main" className="relative min-h-0 flex-1 overflow-x-hidden overflow-y-auto">
        <Suspense fallback={<Loading className="p-4" />}>
          <Outlet />
        </Suspense>
      </main>
      <nav aria-label="Main" className="shrink-0 border-t border-line bg-panel pb-[env(safe-area-inset-bottom)]">
        <ul className="flex">
          {TABS.map((t) => (
            <li key={t.to} className="flex-1">
              <NavLink
                to={t.to}
                end={t.to === '/'}
                className={({ isActive }) => cx('flex h-13 flex-col items-center justify-center gap-0.5 text-2xs', isActive || (t.to === '/crypto' && isMarket(pathname)) ? 'font-semibold text-brass' : 'text-soft')}
              >
                <t.icon size={20} aria-hidden />
                {t.label}
              </NavLink>
            </li>
          ))}
          <li className="flex-1">
            <button type="button" aria-haspopup="dialog" onClick={() => setMore(true)} className={cx('relative flex h-13 w-full flex-col items-center justify-center gap-0.5 text-2xs', inTabs ? 'text-soft' : 'font-semibold text-brass')}>
              <Ellipsis size={20} aria-hidden />
              More
              {!!unread && <span className="dense absolute top-1 left-1/2 ml-2 rounded-full bg-brass px-1.5 text-2xs font-semibold text-on-brass">{unread}</span>}
            </button>
          </li>
        </ul>
      </nav>
      {more && (
        <Dialog title="More" onClose={() => setMore(false)}>
          <ul className="-mx-2">
            {PLACES.filter((p) => !TABS.some((t) => t.to === p.to)).map((p) => (
              <li key={p.to}>
                <NavLink to={p.to} onClick={() => setMore(false)} className={({ isActive }) => cx('flex min-h-12 items-center gap-3 rounded-md px-3 text-md', isActive ? 'bg-raised font-semibold text-brass' : 'hover:bg-hover')}>
                  <p.icon size={19} aria-hidden /> {p.label}
                  {p.to === '/watchlists' && !!unread && <span className="ml-auto text-xs text-brass">{unread} unread</span>}
                </NavLink>
              </li>
            ))}
          </ul>
          <div className="mt-3 border-t border-line pt-3">
            <Connection connected={connected} />
          </div>
        </Dialog>
      )}
    </div>
  );
}

export function Shell({ connected }: { connected: boolean }) {
  const phone = usePhone();
  const [search, setSearch] = useState(false);
  const go = useNavigate();
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement).closest?.('input, textarea, select, [contenteditable]');
      if ((e.key.toLowerCase() === 'k' && (e.ctrlKey || e.metaKey)) || (e.key === '/' && !typing)) {
        e.preventDefault();
        setSearch(true);
      }
    };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, []);
  const Layout = phone ? Mobile : Desktop;
  return (
    <>
      <a href="#main" className="sr-only z-50 bg-brass px-3 py-2 text-on-brass focus:not-sr-only focus:absolute">
        Skip to content
      </a>
      <Layout connected={connected} onSearch={() => setSearch(true)} />
      {search && (
        <SearchDialog
          onClose={() => setSearch(false)}
          onPick={(a) => {
            setSearch(false);
            go(assetPath(a.id));
          }}
        />
      )}
    </>
  );
}
