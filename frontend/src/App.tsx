import { useQuery, useQueryClient } from '@tanstack/react-query';
import { lazy, useCallback, useEffect } from 'react';
import { Route, Routes, useNavigate } from 'react-router-dom';
import { api, OFFLINE } from '@/api/client';
import { useLive, type LiveEvent } from '@/api/live';
import { AnalystProvider } from '@/components/Analyst';
import { AssetActionsProvider } from '@/components/assets';
import { Failure, Loading, Page } from '@/components/data';
import { ToastProvider, useToast } from '@/components/ui';
import { PHONE } from '@/lib/phone';
import { UiSettingsProvider } from '@/lib/ui-settings';
import { Pair } from '@/shell/Pair';
import { Mark, Shell } from '@/shell/Shell';

const Dashboard = lazy(() => import('@/pages/Dashboard'));
const Crypto = lazy(() => import('@/pages/Crypto'));
const Stocks = lazy(() => import('@/pages/Stocks'));
const AssetPage = lazy(() => import('@/pages/Asset'));
const Memes = lazy(() => import('@/pages/Memes'));
const Scanner = lazy(() => import('@/pages/Scanner'));
const News = lazy(() => import('@/pages/News'));
const Analyst = lazy(() => import('@/pages/AnalystPage'));
const Paper = lazy(() => import('@/pages/Paper'));
const Backtest = lazy(() => import('@/pages/Backtest'));
const Lab = lazy(() => import('@/pages/Lab'));
const Watchlists = lazy(() => import('@/pages/Watchlists'));
const Settings = lazy(() => import('@/pages/Settings'));

export function App() {
  const client = useQueryClient();
  const me = useQuery<{ local: boolean; paired: boolean }, Error>({ queryKey: ['me'], queryFn: () => api('access/me'), staleTime: Infinity, refetchInterval: (q) => (q.state.error ? 4000 : false) });
  useEffect(() => {
    const revoked = () => void client.invalidateQueries({ queryKey: ['me'] });
    window.addEventListener('apex:unpaired', revoked);
    return () => window.removeEventListener('apex:unpaired', revoked);
  }, [client]);
  const navigate = useNavigate();

  if (me.data && !me.data.local && !me.data.paired) return <Pair onPaired={() => void client.invalidateQueries()} />;
  if (!me.data)
    return (
      <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center gap-3 p-6">
        <p className="wide flex items-center gap-2 font-bold">
          <Mark /> APEX AI
        </p>
        {me.error ? (
          <>
            <Failure error={me.error} retry={() => void me.refetch()} />
            {me.error.message === OFFLINE && !PHONE && <p className="text-sm text-soft">Start it on the PC with start.bat. This page connects by itself.</p>}
          </>
        ) : (
          <Loading rows={2} />
        )}
      </main>
    );
  return (
    <UiSettingsProvider>
      <ToastProvider onOpen={navigate}>
        <AnalystProvider>
          <AssetActionsProvider>
            <Connected />
          </AssetActionsProvider>
        </AnalystProvider>
      </ToastProvider>
    </UiSettingsProvider>
  );
}

function Connected() {
  const client = useQueryClient();
  const toast = useToast();
  const onEvent = useCallback(
    (e: LiveEvent) => {
      const d = e.data as Record<string, string>;
      if (e.topic === 'alerts' && d.kind === 'fired') toast({ title: d.title!, body: d.body, link: d.link });
      if (e.topic === 'paper' && d.kind === 'fill') toast({ title: `Paper order filled: ${d.symbol}`, body: 'Simulated trade', link: '/paper' });
      if (e.topic === 'paper' && d.kind === 'reject') toast({ title: `Paper order refused: ${d.symbol}`, body: d.reason, link: '/paper', tone: 'bad' });
    },
    [toast],
  );
  const connected = useLive(client, true, onEvent);
  return (
    <Routes>
      <Route element={<Shell connected={connected} />}>
        <Route index element={<Dashboard />} />
        <Route path="crypto" element={<Crypto />} />
        <Route path="stocks" element={<Stocks />} />
        <Route path="asset/:id" element={<AssetPage />} />
        <Route path="memes" element={<Memes />} />
        <Route path="scanner" element={<Scanner />} />
        <Route path="news" element={<News />} />
        <Route path="analyst" element={<Analyst />} />
        <Route path="paper" element={<Paper />} />
        <Route path="backtest" element={<Backtest />} />
        <Route path="lab" element={<Lab />} />
        <Route path="watchlists" element={<Watchlists />} />
        <Route path="settings" element={<Settings />} />
        <Route path="*" element={<Page title="Page not found" intro="Choose a page from the navigation.">{null}</Page>} />
      </Route>
    </Routes>
  );
}
