import { useQueryClient } from '@tanstack/react-query';
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { api } from '@/api/client';
import { useSettings } from '@/api/hooks';
import type { Settings, UiSettings } from '@/api/types';

const DEFAULTS: UiSettings = { tone: 'charcoal', direction: 'green-red', density: 'compact', motion: true, analyst_open: true, nav_open: true, activity_open: false };
const Ctx = createContext<{ ui: UiSettings; change: (part: Partial<UiSettings>) => void }>({ ui: DEFAULTS, change: () => {} });

function remembered(): UiSettings {
  try {
    return { ...DEFAULTS, ...JSON.parse(localStorage.getItem('apex-ui') ?? '{}') };
  } catch {
    return DEFAULTS;
  }
}

/** Appearance is stored on the server and remembered here, so the first paint already has the right colours. */
export function UiSettingsProvider({ children }: { children: ReactNode }) {
  const [ui, setUi] = useState(remembered);
  const client = useQueryClient();
  const saved = useSettings().data?.ui;
  useEffect(() => {
    if (saved) setUi((now) => ({ ...now, ...saved }));
  }, [saved]);
  useEffect(() => {
    Object.assign(document.documentElement.dataset, { tone: ui.tone, direction: ui.direction, density: ui.density, motion: ui.motion ? 'on' : 'off' });
    const ground = getComputedStyle(document.documentElement).getPropertyValue('--ground').trim();
    document.querySelector('meta[name=theme-color]')?.setAttribute('content', ground);
    try {
      localStorage.setItem('apex-ui', JSON.stringify(ui));
    } catch {
      /* only the first paint after a reload uses it */
    }
  }, [ui]);
  const change = useCallback(
    (part: Partial<UiSettings>) => {
      setUi((now) => {
        const next = { ...now, ...part };
        void api('settings/ui', { method: 'PUT', body: next }).catch(() => undefined);
        client.setQueryData<Settings>(['settings'], (old) => (old ? { ...old, ui: next } : old));
        return next;
      });
    },
    [client],
  );
  return <Ctx.Provider value={useMemo(() => ({ ui, change }), [ui, change])}>{children}</Ctx.Provider>;
}
export const useUi = () => useContext(Ctx);

export function useMedia(query: string): boolean {
  const [match, setMatch] = useState(() => window.matchMedia(query).matches);
  useEffect(() => {
    const m = window.matchMedia(query);
    const update = () => setMatch(m.matches);
    update();
    m.addEventListener('change', update);
    return () => m.removeEventListener('change', update);
  }, [query]);
  return match;
}
export const usePhone = () => useMedia('(max-width: 47.99rem)');

const listeners = new Set<() => void>();
let ticker = 0;
/** Seconds since 1970, updated once a second for every visible age. One timer serves all of them. */
export function useNow(): number {
  const [now, setNow] = useState(() => Date.now() / 1000);
  useEffect(() => {
    const update = () => setNow(Date.now() / 1000);
    listeners.add(update);
    if (listeners.size === 1) ticker = window.setInterval(() => document.visibilityState === 'visible' && listeners.forEach((l) => l()), 1000);
    return () => {
      listeners.delete(update);
      if (!listeners.size) clearInterval(ticker);
    };
  }, []);
  return now;
}

/** The value once it has not changed for a moment, so typing does not start a request for each letter. */
export function useSettled<T>(value: T, ms = 250): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setSettled(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return settled;
}
