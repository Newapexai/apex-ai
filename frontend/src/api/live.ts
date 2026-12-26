import type { QueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { PHONE } from '@/lib/phone';

export interface LiveEvent {
  topic: string;
  ts: number;
  data: Record<string, unknown>;
}

const REFRESH: Record<string, string[]> = {
  market: ['market', 'quotes', 'asset', 'paper'],
  news: ['news', 'feeds'],
  scanner: ['scanner'],
  paper: ['paper'],
  alerts: ['alerts', 'status'],
  lab: ['lab'],
  devices: ['devices'],
};

/** One connection per tab. The server says what changed; the matching queries are read again. */
export function useLive(client: QueryClient, enabled: boolean, onEvent: (e: LiveEvent) => void): boolean {
  const [connected, setConnected] = useState(true);
  useEffect(() => {
    if (!enabled) return;
    if (PHONE) {
      const heard = (e: Event) => {
        const event = (e as CustomEvent<LiveEvent>).detail;
        if (event.topic === 'all') void client.invalidateQueries();
        for (const topic of REFRESH[event.topic] ?? []) void client.invalidateQueries({ queryKey: [topic] });
        onEvent(event);
      };
      window.addEventListener('apex:event', heard);
      return () => window.removeEventListener('apex:event', heard);
    }
    let source: EventSource | null = null;
    let lost = 0;
    let wasLost = false;
    const open = () => {
      source = new EventSource('/api/events');
      source.onopen = () => {
        clearTimeout(lost);
        setConnected(true);
        if (wasLost) void client.invalidateQueries();
        wasLost = false;
      };
      source.onerror = () => {
        wasLost = true;
        clearTimeout(lost);
        lost = window.setTimeout(() => setConnected(false), 2500);
      };
      source.onmessage = (m) => {
        const event = JSON.parse(m.data) as LiveEvent;
        for (const topic of REFRESH[event.topic] ?? []) void client.invalidateQueries({ queryKey: [topic] });
        onEvent(event);
      };
    };
    // A browser allows six connections to one server, so tabs in the background give theirs back.
    // iOS suspends a hidden app anyway. Coming back reads everything again.
    let rest = 0;
    const visible = () => {
      clearTimeout(rest);
      if (document.visibilityState === 'hidden') {
        rest = window.setTimeout(() => {
          source?.close();
          wasLost = true;
        }, 20_000);
      } else if (!source || source.readyState === EventSource.CLOSED) open();
    };
    open();
    document.addEventListener('visibilitychange', visible);
    return () => {
      document.removeEventListener('visibilitychange', visible);
      clearTimeout(lost);
      clearTimeout(rest);
      source?.close();
    };
  }, [client, enabled, onEvent]);
  return connected;
}
