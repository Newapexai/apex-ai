/**
 * A second copy of the user's data. iPhones may delete what a web page stored when it was not opened for some days.
 * Where the page host offers private storage for each person, every part is also kept there. Elsewhere this does nothing.
 */
import { adopt, COPIED, onChange, raw, read, stamps, write } from './store';

interface Snapshot {
  docs: { id: string; data(): Record<string, unknown> | undefined }[];
  metadata: { fromCache: boolean };
}
interface Collection {
  doc(id: string): { set(data: Record<string, unknown>): Promise<void> };
  onSnapshot(next: (s: Snapshot) => void, error: (e: { code: string }) => void): () => void;
}
interface Host {
  use(name: 'db'): Promise<{ collection(path: string): Collection } | null>;
  use(name: 'user'): Promise<{ id(): Promise<string | null> } | null>;
}

export const copy: { state: 'waiting' | 'on' | 'off'; large: string[] } = { state: 'off', large: [] };
const LIMIT = 250_000; // bytes; the storage refuses a part above 256 KiB
let home: Collection | null = null;
const waiting = new Map<string, ReturnType<typeof setTimeout>>();
const busy = new Set<string>();

function push(key: string, delay = 1500): void {
  if (!home || copy.state !== 'on') return;
  clearTimeout(waiting.get(key));
  waiting.set(key, setTimeout(() => void send(key), delay));
}
async function send(key: string): Promise<void> {
  waiting.delete(key);
  if (busy.has(key)) return push(key); // one write at a time for each part
  const body = { text: raw(key), at: stamps()[key] ?? Date.now() };
  copy.large = copy.large.filter((k) => k !== key);
  if (new TextEncoder().encode(JSON.stringify(body)).length > LIMIT) return void copy.large.push(key);
  busy.add(key);
  try {
    await home!.doc(key).set(body);
  } catch (e) {
    const { code } = e as { code?: string };
    if (code === 'unavailable' || code === 'resource_exhausted') setTimeout(() => push(key), 20_000 + Math.random() * 20_000);
    else (home = null), (copy.state = 'off'); // refused for good, so the phone's own storage has to do
  } finally {
    busy.delete(key);
  }
}

/** The newer version of each part wins. In a browser that knows nothing yet, the second copy wins over the empty start account. */
function merge(snapshot: Snapshot, first: boolean): boolean {
  const known = !first || read('joined', false);
  const theirs = new Map<string, number>();
  let news = false;
  for (const d of snapshot.docs) {
    const { text, at } = d.data() ?? {};
    if (!COPIED.includes(d.id) || typeof at !== 'number' || (text !== null && typeof text !== 'string')) continue;
    try {
      if (text !== null) JSON.parse(text);
    } catch {
      continue;
    }
    theirs.set(d.id, at);
    if (known && at <= (stamps()[d.id] ?? 0)) continue;
    if (raw(d.id) !== text) news = true;
    adopt(d.id, text, at);
  }
  if (first) {
    write('joined', true);
    for (const key of COPIED) if (stamps()[key] && stamps()[key]! > (theirs.get(key) ?? 0)) push(key);
  }
  return news;
}

/** Resolves when the app may show the user's data: at once in a browser that has it, after a short wait in one that does not. */
export function join(refresh: () => void, wait = 6000): Promise<void> {
  const host = (globalThis as { claude?: Host }).claude;
  if (typeof host?.use !== 'function') return Promise.resolve();
  copy.state = 'waiting';
  onChange(push);
  const opened = (async () => {
    const [db, user] = await Promise.all([host.use('db'), host.use('user')]);
    const id = await user?.id();
    if (!db || !id) return void (copy.state = 'off');
    home = db.collection(`data/users/${id}`);
    await new Promise<void>((done) => {
      let first = true;
      home!.onSnapshot(
        (s) => {
          if (!home || s.metadata.fromCache) return; // not confirmed yet, so it proves nothing
          copy.state = 'on';
          const news = merge(s, first);
          first = false;
          if (news) refresh();
          done();
        },
        () => {
          copy.state = 'off';
          done();
        },
      );
    });
  })().catch(() => void (copy.state = 'off'));
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') for (const [key, timer] of [...waiting]) (clearTimeout(timer), void send(key));
  });
  return read('joined', false) ? Promise.resolve() : Promise.race([opened, new Promise<void>((r) => setTimeout(r, wait))]);
}
