import { beforeEach, describe, expect, it, vi } from 'vitest';

/** A stand-in for the private storage of the page host. */
function host(docs: Record<string, { text: string | null; at: number }> = {}, fault?: string) {
  let tell: (s: unknown) => void = () => undefined;
  const shot = (fromCache = false) => ({ metadata: { fromCache }, docs: Object.entries(docs).map(([id, d]) => ({ id, data: () => Object.freeze({ ...d }) })) });
  const collection = {
    doc: (id: string) => ({
      set: async (d: { text: string | null; at: number }) => {
        if (fault) throw { code: fault };
        docs[id] = d;
        tell(shot());
      },
    }),
    onSnapshot: (next: (s: unknown) => void) => {
      tell = next;
      queueMicrotask(() => (next({ metadata: { fromCache: true }, docs: [] }), next(shot())));
      return () => undefined;
    },
  };
  return { docs, tell: () => tell(shot()), use: async (name: string) => (name === 'user' ? { id: async () => 'u1' } : { collection: (path: string) => (expect(path).toBe('data/users/u1'), collection) }) };
}
async function start(fake: unknown) {
  vi.resetModules();
  vi.stubGlobal('claude', fake);
  return { store: await import('./store'), copy: await import('./copy') };
}
const rest = () => vi.advanceTimersByTimeAsync(3000);
beforeEach(() => {
  localStorage.clear();
  vi.useFakeTimers({ now: 1_800_000_000_000 });
});

describe('second copy', () => {
  it('does nothing without a host', async () => {
    const { copy, store } = await start(undefined);
    await copy.join(() => undefined);
    store.write('paper', { cash: 1 });
    expect(copy.copy.state).toBe('off');
  });
  it('sends what the user changes, and nothing twice', async () => {
    const fake = host();
    const { copy, store } = await start(fake);
    await copy.join(() => undefined);
    store.write('paper', { cash: 5 });
    store.write('backtests', [1]);
    await rest();
    expect(Object.keys(fake.docs)).toEqual(['paper']);
    expect(fake.docs.paper!.text).toBe('{"cash":5}');
    const { at } = fake.docs.paper!;
    store.write('paper', { cash: 5 });
    await rest();
    expect(fake.docs.paper!.at).toBe(at);
  });
  it('brings the account back after the phone deleted its data, even over a newer empty start account', async () => {
    const fake = host({ paper: { text: '{"cash":42}', at: 1000 } });
    const { copy, store } = await start(fake);
    store.write('paper', { cash: 100_000 });
    const refresh = vi.fn();
    await copy.join(refresh);
    await rest();
    expect(store.read('paper', null)).toEqual({ cash: 42 });
    expect(refresh).toHaveBeenCalledOnce();
    expect(fake.docs.paper!.text).toBe('{"cash":42}');
  });
  it('keeps the newer version of each part in a browser that joined before', async () => {
    localStorage.setItem('apex-phone:joined', 'true');
    localStorage.setItem('apex-phone:paper', '{"cash":7}');
    localStorage.setItem('apex-phone:alerts', '[1]');
    localStorage.setItem('apex-phone:stamps', '{"paper":2000,"alerts":10}');
    const fake = host({ paper: { text: '{"cash":42}', at: 1000 }, alerts: { text: '[1,2]', at: 20 }, junk: { text: '1', at: 9e15 }, lab: { text: 'broken{', at: 9e15 } });
    const { copy, store } = await start(fake);
    await copy.join(() => undefined);
    await rest();
    expect(store.read('paper', null)).toEqual({ cash: 7 });
    expect(fake.docs.paper!.text).toBe('{"cash":7}');
    expect(store.read('alerts', null)).toEqual([1, 2]);
    expect(store.raw('lab')).toBeNull();
    expect(store.raw('junk')).toBeNull();
  });
  it('erases the copy too', async () => {
    const fake = host({ watchlists: { text: '[3]', at: 1000 } });
    const { copy, store } = await start(fake);
    await copy.join(() => undefined);
    store.erase();
    await rest();
    expect(fake.docs.watchlists!.text).toBeNull();
    fake.tell();
    expect(store.raw('watchlists')).toBeNull();
  });
  it('stops when the host refuses, and the data stays on the phone', async () => {
    const { copy, store } = await start(host({}, 'invalid_argument'));
    await copy.join(() => undefined);
    store.write('paper', { cash: 5 });
    await rest();
    expect(copy.copy.state).toBe('off');
    expect(store.read('paper', null)).toEqual({ cash: 5 });
  });
  it('does not wait longer than the limit for a host that never answers', async () => {
    const { copy } = await start({ use: () => new Promise(() => undefined) });
    const done = vi.fn();
    void copy.join(() => undefined).then(done);
    await vi.advanceTimersByTimeAsync(5900);
    expect(done).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(200);
    expect(done).toHaveBeenCalled();
  });
});
