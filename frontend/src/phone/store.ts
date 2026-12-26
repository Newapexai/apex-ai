/** What belongs to the user stays in this browser: account, lists, alerts, forecasts, questions and settings. */
const PREFIX = 'apex-phone:';
const memory = new Map<string, string>();

function works(): boolean {
  try {
    localStorage.setItem(`${PREFIX}test`, '1');
    localStorage.removeItem(`${PREFIX}test`);
    return true;
  } catch {
    return false;
  }
}
/** False when the browser refuses to keep data, for example in a private window. Everything then lasts until the page closes. */
export const keeps = works();

/** The stored text of one part, or null. */
export function raw(key: string): string | null {
  try {
    return memory.get(key) ?? (keeps ? localStorage.getItem(PREFIX + key) : null);
  } catch {
    return null;
  }
}
function put(key: string, text: string | null): void {
  try {
    if (!keeps) throw new Error('no storage');
    if (text === null) localStorage.removeItem(PREFIX + key);
    else localStorage.setItem(PREFIX + key, text);
    memory.delete(key);
  } catch {
    // Full or refused: keep it at least until the page closes.
    if (text === null) memory.delete(key);
    else memory.set(key, text);
  }
}
export function read<T>(key: string, fallback: T): T {
  try {
    const text = raw(key);
    return text === null ? fallback : (JSON.parse(text) as T);
  } catch {
    return fallback;
  }
}
const KEYS = ['paper', 'paper-config', 'watchlists', 'alerts', 'events', 'lab', 'lab-auto', 'conversations', 'settings', 'scanner', 'backtests', 'feeds-off'];

/** Backtests are large and can be run again, so they are not part of the second copy. */
export const COPIED = KEYS.filter((k) => k !== 'backtests');

/* ---- when each part was last changed, so that the second copy and this browser can agree on the newer one ---- */
let changed: (key: string) => void = () => undefined;
export const onChange = (tell: (key: string) => void): void => void (changed = tell);
export const stamps = (): Record<string, number> => read('stamps', {});
const stamp = (key: string, at: number): void => put('stamps', JSON.stringify({ ...stamps(), [key]: at }));
function set(key: string, text: string | null): void {
  if (raw(key) === text) return;
  put(key, text);
  if (!COPIED.includes(key)) return;
  stamp(key, Date.now());
  changed(key);
}
export function write<T>(key: string, value: T): T {
  set(key, JSON.stringify(value));
  return value;
}
/** Takes over a part from the second copy without sending it back. */
export function adopt(key: string, text: string | null, at: number): void {
  put(key, text);
  stamp(key, at);
}

/** Everything of the user as one text, to keep elsewhere or to move to another phone. */
export const backup = (): string => JSON.stringify({ app: 'apex-ai-phone', version: 1, saved_at: new Date().toISOString(), data: Object.fromEntries(KEYS.map((k) => [k, read(k, null)]).filter(([, v]) => v !== null)) });
export function restore(text: string): void {
  let file: { app?: string; data?: Record<string, unknown> };
  try {
    file = JSON.parse(text) as typeof file;
  } catch {
    throw new RangeError('This is not a complete backup text');
  }
  if (file?.app !== 'apex-ai-phone' || typeof file.data !== 'object' || !file.data) throw new RangeError('This text is not a backup of this app');
  for (const k of KEYS) if (file.data[k] !== undefined) write(k, file.data[k]);
}
export function erase(): void {
  for (const k of KEYS) set(k, null);
}
