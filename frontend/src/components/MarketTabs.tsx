import { NavLink } from 'react-router-dom';
import { cx } from './ui';

/** Phones reach the three market pages from one tab of the bottom navigation. */
export function MarketTabs() {
  return (
    <nav aria-label="Markets" className="mb-3 flex gap-5 border-b border-line text-md md:hidden">
      {[
        ['/crypto', 'Crypto'],
        ['/stocks', 'Stocks'],
        ['/memes', 'Meme coins'],
      ].map(([to, label]) => (
        <NavLink key={to} to={to!} className={({ isActive }) => cx('-mb-px flex min-h-11 items-center border-b-2', isActive ? 'border-brass font-semibold' : 'border-transparent text-soft')}>
          {label}
        </NavLink>
      ))}
    </nav>
  );
}
