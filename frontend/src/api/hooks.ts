import { keepPreviousData, useMutation, useQuery, useQueryClient, type UseQueryResult } from '@tanstack/react-query';
import { api, ApiError, enc } from './client';
import type * as T from './types';

const S = 1000;
export type Query<D> = UseQueryResult<D, Error>;

function useGet<D>(key: unknown[], path: string, refresh = 0, options: { enabled?: boolean; keep?: boolean; stale?: number } = {}): Query<D> {
  return useQuery<D, Error>({
    queryKey: key,
    queryFn: ({ signal }) => api<D>(path, { signal }),
    // A source that was busy is asked again soon, so a page heals without a click.
    refetchInterval: ({ state }) => (state.data === undefined && state.error instanceof ApiError && state.error.status === 503 ? 15 * S : refresh || false),
    staleTime: options.stale ?? Math.max(refresh / 2, 5 * S),
    enabled: options.enabled ?? true,
    placeholderData: options.keep ? keepPreviousData : undefined,
  });
}

/* The first part of each key is the topic that the server's live events use. */
export const useStatus = () => useGet<T.SystemStatus>(['status'], 'status', 30 * S);
export const useSettings = () => useGet<T.Settings>(['settings'], 'settings', 0, { stale: Infinity });
export const useCrypto = () => useGet<T.Rows<T.Coin>>(['market', 'crypto'], 'crypto', 60 * S);
export const useGlobal = () => useGet<T.Value<T.GlobalStats>>(['market', 'global'], 'crypto/global', 300 * S);
export const useTrending = () => useGet<T.Value<T.TrendingCoin[]>>(['market', 'trending'], 'crypto/trending', 600 * S);
export const useSentiment = () => useGet<T.Value<T.Sentiment>>(['market', 'sentiment'], 'crypto/sentiment', 1800 * S);
export const useStocks = () => useGet<T.Rows<T.Stock>>(['market', 'stocks'], 'stocks', 120 * S);
export const useEtfs = () => useGet<T.Rows<T.Stock>>(['market', 'etfs'], 'stocks/etfs', 120 * S);
export const useIndices = () => useGet<T.Rows<T.Stock>>(['market', 'indices'], 'stocks/indices', 120 * S);
export const useMovers = (kind: 'crypto' | 'stock', limit = 6) => useGet<T.Movers>(['market', 'movers', kind, limit], `movers?kind=${kind}&limit=${limit}`, 60 * S);
export const useVolatility = () => useGet<T.Volatility>(['market', 'volatility'], 'volatility', 1800 * S);
export const useCorrelation = (assets: string[], days: number) =>
  useGet<{ assets: T.Asset[]; matrix: (number | null)[][]; note: string; missing: string[] }>(['correlation', assets, days], `correlation?assets=${enc(assets.join(','))}&days=${days}`, 0, {
    enabled: assets.length > 1,
    stale: 1800 * S,
    keep: true,
  });

export const useAsset = (id: string) => useGet<T.AssetInfo>(['asset', id], `assets/${enc(id)}`, 20 * S);
export const useCandles = (id: string, interval: T.Interval) => useGet<T.Candles>(['candles', id, interval], `assets/${enc(id)}/candles?interval=${interval}`, 60 * S);
export const useAnalysis = (id: string, interval: T.Interval) => useGet<T.Analysis>(['analysis', id, interval], `assets/${enc(id)}/analysis?interval=${interval}`, 300 * S, { keep: true });
export const useCoinDetail = (id: string, enabled: boolean) => useGet<T.Value<T.CoinDetail>>(['detail', id], `crypto/${enc(id)}/detail`, 0, { enabled, stale: 3600 * S });
export const useQuotes = (ids: string[]) =>
  useGet<Record<string, T.Quote | { error: string }>>(['quotes', [...ids].sort()], `quotes?ids=${enc([...ids].sort().join(','))}`, 20 * S, { enabled: ids.length > 0, keep: true });
export const useSearch = (q: string) => useGet<T.Asset[]>(['search', q], `search?q=${enc(q)}`, 0, { enabled: q.trim().length > 0, keep: true, stale: 60 * S });

export const useScanner = () => {
  const query = useGet<T.Scanner>(['scanner'], 'scanner', 60 * S);
  const running = query.data?.progress.running ?? false;
  // While a scan runs, follow its progress closely.
  useGet(['scanner'], 'scanner', running ? 1.5 * S : 0, { enabled: running });
  return query;
};
export const useScannerConfig = () => useGet<T.ScannerConfig>(['scanner-config'], 'scanner/config');
export const useMemes = () => useGet<T.Memes>(['memes'], 'memes', 60 * S);
export const useMeme = (id: string, enabled = true) => useGet<T.Meme>(['meme', id], `memes/${enc(id)}`, 60 * S, { enabled });
export const useNews = (filter: Record<string, string | undefined>, limit = 60) => {
  const q = new URLSearchParams({ limit: String(limit) });
  for (const [k, v] of Object.entries(filter)) if (v) q.set(k, v);
  return useGet<T.News>(['news', q.toString()], `news?${q}`, 300 * S, { keep: true });
};
export const useFeeds = () => useGet<T.Feed[]>(['feeds'], 'news/feeds');

export const usePortfolio = () => useGet<T.Portfolio>(['paper', 'portfolio'], 'paper', 30 * S);
export const usePerformance = () => useGet<T.Performance>(['paper', 'performance'], 'paper/performance', 300 * S);
export const usePaperHistory = () => useGet<{ orders: T.PaperOrder[]; fills: T.Fill[] }>(['paper', 'history'], 'paper/history', 0);
export const usePaperConfig = () => useGet<T.PaperConfig>(['paper', 'config'], 'paper/config');
export const useCatalogue = () => useGet<T.Catalogue>(['catalogue'], 'backtests/catalogue', 0, { stale: Infinity });
export const useBacktests = () => useGet<T.BacktestSummary[]>(['backtests'], 'backtests');
export const useBacktest = (id: number | null) => useGet<T.Backtest>(['backtest', id], `backtests/${id}`, 0, { enabled: id !== null, stale: Infinity });
export const useLab = () => useGet<T.Lab>(['lab', 'overview'], 'lab', 120 * S);
export const usePredictions = () => useGet<T.Prediction[]>(['lab', 'predictions'], 'lab/predictions?limit=200', 120 * S);
export const useWatchlists = () => useGet<T.Watchlist[]>(['watchlists'], 'watchlists', 0, { stale: 60 * S });
export const useAlerts = () => useGet<T.Alerts>(['alerts'], 'alerts', 60 * S);
export const useConversations = () => useGet<T.Conversation[]>(['conversations'], 'analyst/conversations');
export const useAiStatus = () => useGet<T.AiStatus>(['ai'], 'analyst/status', 60 * S);
export const useDevices = () => useGet<T.Device[]>(['devices'], 'access/devices', 30 * S);

/** A change on the server, followed by a refresh of the topics it touches. */
export function useAction<V, R = unknown>(run: (input: V) => Promise<R>, topics: string[]) {
  const client = useQueryClient();
  return useMutation<R, Error, V>({
    mutationFn: run,
    onSuccess: () => Promise.all(topics.map((t) => client.invalidateQueries({ queryKey: [t] }))).then(() => undefined),
  });
}

/** Star or unstar an asset. The screen changes at once and goes back if the server refuses. */
export function useStar(assetId: string) {
  const client = useQueryClient();
  const lists = useWatchlists().data;
  const favourites = lists?.find((l) => l.is_favorites);
  const starred = favourites?.items.some((i) => i.asset_id === assetId) ?? false;
  const toggle = useMutation<T.Watchlist[], Error, void>({
    mutationFn: () => api(`watchlists/${favourites!.id}/items/${enc(assetId)}`, { method: starred ? 'DELETE' : 'PUT' }),
    onMutate: () => {
      client.setQueryData<T.Watchlist[]>(['watchlists'], (old) =>
        old?.map((l) =>
          l.is_favorites ? { ...l, items: starred ? l.items.filter((i) => i.asset_id !== assetId) : [...l.items, { asset_id: assetId, symbol: '', name: '' }] } : l,
        ),
      );
    },
    onSuccess: (data) => client.setQueryData(['watchlists'], data),
    onError: () => client.invalidateQueries({ queryKey: ['watchlists'] }),
  });
  return { starred, ready: !!favourites, toggle: () => toggle.mutate(), error: toggle.error };
}
