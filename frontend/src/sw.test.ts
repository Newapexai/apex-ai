import { readFileSync } from 'node:fs';
import { beforeEach, expect, test, vi } from 'vitest';

/** Runs public/sw.js against a small in-memory cache. */
type Listener = (event: unknown) => void;
const source = readFileSync('public/sw.js', 'utf8');
const origin = 'https://192.168.1.20:8788';
let on: Record<string, Listener>;
let stores: Map<string, Map<string, Response>>;
let network: ReturnType<typeof vi.fn<(r: unknown) => Promise<Response>>>;

const key = (r: string | { url: string }) => new URL(typeof r === 'string' ? r : r.url, origin).href;
const caches = {
  open: async (name: string) => {
    if (!stores.has(name)) stores.set(name, new Map());
    const store = stores.get(name)!;
    return {
      put: async (r: string | { url: string }, v: Response) => void store.set(key(r), v),
      match: async (r: string | { url: string }) => store.get(key(r))?.clone(),
      keys: async () => [...store.keys()].map((url) => ({ url })),
      delete: async (r: { url: string }) => store.delete(key(r)),
      addAll: async () => undefined,
    };
  },
  keys: async () => [...stores.keys()],
  delete: async (name: string) => stores.delete(name),
};

beforeEach(() => {
  on = {};
  stores = new Map();
  network = vi.fn();
  const self = { addEventListener: (name: string, f: Listener) => (on[name] = f), location: { origin }, clients: { claim: vi.fn() }, skipWaiting: vi.fn() };
  new Function('self', 'caches', 'fetch', source)(self, caches, network);
});

const ask = async (path: string, init: { method?: string; mode?: string } = {}) => {
  let answer: Promise<Response> | undefined;
  on.fetch!({ request: { url: origin + path, method: init.method ?? 'GET', mode: init.mode ?? 'cors' }, respondWith: (r: Promise<Response>) => (answer = r) });
  const response = await answer;
  await new Promise((r) => setTimeout(r));
  return response;
};
const html = () => new Response('<html>app</html>', { headers: { 'content-type': 'text/html' } });

test('shows the last answer when the PC is away, and says so', async () => {
  network.mockResolvedValueOnce(Response.json({ equity: 1 }));
  expect((await ask('/api/paper'))?.headers.get('x-apex-offline')).toBeNull();
  network.mockRejectedValueOnce(new TypeError('offline'));
  const old = await ask('/api/paper');
  expect(old?.headers.get('x-apex-offline')).toBe('1');
  expect(await old?.json()).toEqual({ equity: 1 });
});

test('leaves orders, live events, downloads and access control alone', async () => {
  expect(await ask('/api/paper/orders', { method: 'POST' })).toBeUndefined();
  for (const path of ['/api/events', '/api/access/devices', '/api/access/code', '/api/backup', '/api/export/trades.csv', '/api/push/key', '/api/providers']) expect(await ask(path)).toBeUndefined();
  expect(network).not.toHaveBeenCalled();
});

test('a removed device loses the stored answers', async () => {
  network.mockResolvedValueOnce(Response.json({ equity: 1 }));
  await ask('/api/paper');
  network.mockResolvedValueOnce(new Response('{}', { status: 401 }));
  await ask('/api/watchlists');
  network.mockRejectedValue(new TypeError('offline'));
  await expect(ask('/api/paper')).rejects.toThrow('offline');
});

test('opens without a connection, also after the certificate was downloaded', async () => {
  network.mockResolvedValueOnce(html());
  await ask('/', { mode: 'navigate' });
  network.mockResolvedValueOnce(new Response('certificate', { headers: { 'content-type': 'application/x-x509-ca-cert' } }));
  await ask('/apex-ca.crt', { mode: 'navigate' });
  network.mockRejectedValueOnce(new TypeError('offline'));
  expect(await (await ask('/scanner', { mode: 'navigate' }))?.text()).toBe('<html>app</html>');
});
