"use client";

import { createContext, type ReactNode, useCallback, useContext, useEffect, useRef, useState } from "react";
import { api, message } from "./api";

export type Event = { type: "scan" | "order" | "position" | "ping"; id?: string; status?: string; value?: number; gain?: number };
type Listener = (e: Event) => void;
const Live = createContext<{ on: (l: Listener) => () => void; connected: boolean }>({ on: () => () => {}, connected: false });

/** One connection for all pages. While it is down, pages keep loading at their own interval. */
export function LiveProvider({ children }: { children: ReactNode }) {
  const listeners = useRef(new Set<Listener>());
  const [connected, setConnected] = useState(false);
  useEffect(() => {
    let ws: WebSocket | null = null, timer: ReturnType<typeof setTimeout>, wait = 1000, ended = false;
    const open = () => {
      ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/ws`);
      ws.onopen = () => { wait = 1000; setConnected(true); };
      ws.onmessage = (m) => { const e = JSON.parse(m.data) as Event; listeners.current.forEach((l) => l(e)); };
      ws.onclose = () => { setConnected(false); if (!ended) { timer = setTimeout(open, wait); wait = Math.min(wait * 2, 30_000); } };
    };
    open();
    return () => { ended = true; clearTimeout(timer); ws?.close(); };
  }, []);
  const on = useCallback((l: Listener) => { listeners.current.add(l); return () => { listeners.current.delete(l); }; }, []);
  return <Live value={{ on, connected }}>{children}</Live>;
}

export const useLive = () => useContext(Live);

export function useEvents(types: Event["type"][], run: (e: Event) => void) {
  const { on } = useLive();
  const latest = useRef(run);
  useEffect(() => { latest.current = run; });
  const key = types.join();
  useEffect(() => on((e) => { if (key.split(",").includes(e.type)) latest.current(e); }), [on, key]);
}

/** Loads a path, again when an event of the given types arrives, and at the latest every `every` seconds. A null path loads nothing. */
export function useApi<T>(path: string | null, types: Event["type"][] = [], every = 0) {
  const [state, setState] = useState<{ path: string | null; data?: T; error?: string }>({ path: null });
  const turn = useRef(0);
  const load = useCallback(async () => {
    if (!path) return;
    const mine = ++turn.current;
    try {
      const data = await api<T>(path);
      if (mine === turn.current) setState({ path, data });
    } catch (e) {
      // Old figures stay visible on a failed refresh, together with the error.
      if (mine === turn.current) setState((s) => ({ path, data: s.path === path ? s.data : undefined, error: message(e) }));
    }
  }, [path]);
  useEffect(() => {
    void load();
    if (!every) return;
    const t = setInterval(() => { if (!document.hidden) void load(); }, every * 1000);
    return () => clearInterval(t);
  }, [load, every]);
  useEvents(types, () => void load());
  const same = state.path === path;
  return { data: same ? state.data : undefined, error: same ? state.error : undefined, reload: load };
}
