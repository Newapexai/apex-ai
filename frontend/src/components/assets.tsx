import { Bell, Star, Wallet } from 'lucide-react';
import { createContext, useContext, useMemo, useState, type ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { useStar } from '@/api/hooks';
import type { Asset } from '@/api/types';
import { AlertDialog } from './AlertDialog';
import { AssetIcon } from './data';
import { OrderTicket } from './OrderTicket';
import { cx, IconButton } from './ui';

interface Actions {
  trade: (assetId: string, side?: 'buy' | 'sell') => void;
  alert: (asset?: Asset, current?: number) => void;
}
const Ctx = createContext<Actions>({ trade: () => {}, alert: () => {} });
export const useAssetActions = () => useContext(Ctx);

/** One order ticket and one alert form for the whole app. */
export function AssetActionsProvider({ children }: { children: ReactNode }) {
  const [ticket, setTicket] = useState<{ id: string; side?: 'buy' | 'sell' } | null>(null);
  const [alert, setAlert] = useState<{ asset?: Asset; current?: number } | null>(null);
  const value = useMemo<Actions>(() => ({ trade: (id, side) => setTicket({ id, side }), alert: (asset, current) => setAlert({ asset, current }) }), []);
  return (
    <Ctx.Provider value={value}>
      {children}
      {ticket && <OrderTicket assetId={ticket.id} side={ticket.side} onClose={() => setTicket(null)} />}
      {alert && <AlertDialog asset={alert.asset} current={alert.current} onClose={() => setAlert(null)} />}
    </Ctx.Provider>
  );
}

export function StarButton({ id, symbol, className }: { id: string; symbol: string; className?: string }) {
  const { starred, ready, toggle } = useStar(id);
  return (
    <IconButton label={starred ? `Remove ${symbol} from favourites` : `Add ${symbol} to favourites`} aria-pressed={starred} disabled={!ready} active={starred} onClick={toggle} className={cx('relative z-10', className)}>
      <Star size={15} fill={starred ? 'currentColor' : 'none'} />
    </IconButton>
  );
}
export function TradeButton({ id, symbol }: { id: string; symbol: string }) {
  const { trade } = useAssetActions();
  return (
    <IconButton label={`Paper trade ${symbol}`} onClick={() => trade(id)} className="relative z-10">
      <Wallet size={15} />
    </IconButton>
  );
}
export function AlertButton({ asset, current }: { asset: Asset; current?: number }) {
  const { alert } = useAssetActions();
  return (
    <IconButton label={`New alert for ${asset.symbol}`} onClick={() => alert(asset, current)} className="relative z-10">
      <Bell size={15} />
    </IconButton>
  );
}

export const assetPath = (id: string) => `/asset/${encodeURIComponent(id)}`;

/** Symbol and name. The link covers the whole row it stands in. */
export function AssetName({ id, symbol, name, image, cover = true, stacked }: { id: string; symbol: string; name: string; image?: string | null; cover?: boolean; stacked?: boolean }) {
  return (
    <span className="flex min-w-0 items-center gap-2">
      <AssetIcon image={image} symbol={symbol} size={stacked ? 26 : 18} />
      <Link to={assetPath(id)} className={cx('max-w-56 min-w-0 truncate hover:text-brass', cover && 'cell-link', stacked && 'leading-tight')}>
        <span className={cx('font-semibold', stacked && 'block')}>{symbol.replace(/^\^/, '')}</span> {(stacked || name.toUpperCase() !== symbol.toUpperCase()) && <span className={cx('text-soft', stacked && 'block truncate text-xs')}>{name}</span>}
      </Link>
    </span>
  );
}
