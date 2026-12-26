/** Pages of the phone edition. The page may be shown inside another one, so the address only gets a short plain name after the #. */
import { useEffect, type ReactNode } from 'react';
import { MemoryRouter, useLocation, useNavigate } from 'react-router-dom';
import { PLACES } from '@/shell/nav';

const NAMES = Object.fromEntries(PLACES.map((p) => [p.to, p.to === '/' ? 'home' : p.to === '/settings' ? 'options' : p.to.slice(1)]));
const seen = new Map<string, string>();

export function nameOf(path: string): string | null {
  if (NAMES[path]) return NAMES[path];
  if (!path.startsWith('/asset/')) return null;
  const name = `asset-${decodeURIComponent(path.slice(7)).replace(/[^A-Za-z0-9]+/g, '-')}`;
  seen.set(name, path);
  return name;
}
export function pathOf(hash: string): string | null {
  const name = hash.replace(/^#/, '');
  const place = Object.entries(NAMES).find(([, n]) => n === name);
  if (place) return place[0];
  if (seen.has(name)) return seen.get(name)!;
  const [, kind, ref] = /^asset-(crypto|stock|etf|index|dex)-(.+)$/.exec(name) ?? [];
  if (!kind || !ref) return null;
  const id = kind === 'index' ? `^${ref}` : kind === 'stock' || kind === 'etf' ? ref.replace('-', '.') : kind === 'dex' ? ref.replace('-', ':') : ref;
  return `/asset/${encodeURIComponent(`${kind}:${id}`)}`;
}

function Address() {
  const { pathname } = useLocation();
  const go = useNavigate();
  useEffect(() => {
    const name = nameOf(pathname);
    if (name && location.hash !== `#${name}` && !(name === 'home' && !location.hash)) location.hash = name;
  }, [pathname]);
  useEffect(() => {
    const changed = () => {
      const path = location.hash ? pathOf(location.hash) : '/';
      if (path && path !== pathname) void go(path);
    };
    window.addEventListener('hashchange', changed);
    return () => window.removeEventListener('hashchange', changed);
  }, [go, pathname]);
  return null;
}
export const PhoneRouter = ({ children }: { children: ReactNode }) => (
  <MemoryRouter initialEntries={[pathOf(location.hash) ?? '/']}>
    <Address />
    {children}
  </MemoryRouter>
);
