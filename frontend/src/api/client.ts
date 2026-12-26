import { PHONE } from '@/lib/phone';

/** Everything the browser asks goes to the APEX AI server on the same origin. In the phone edition the page answers by itself. */
export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public reasons: string[] = [],
  ) {
    super(message);
  }
}

export const OFFLINE = PHONE ? 'The app could not load its data' : 'The APEX AI server does not answer';

interface Init {
  method?: string;
  headers?: Record<string, string>;
  body?: string;
  signal?: AbortSignal;
}
// Written out instead of PHONE, so that the build of the PC version leaves the phone files out.
const request = (path: string, init: Init): Promise<Response> => (import.meta.env.MODE === 'phone' ? import('@/phone/server').then((m) => m.handle(path, init)) : fetch(`/api/${path}`, init));

async function toError(r: Response): Promise<ApiError> {
  try {
    const body = await r.json();
    return new ApiError(r.status, String(body.error ?? 'Unexpected answer'), body.reasons ?? []);
  } catch {
    return new ApiError(r.status, r.status >= 502 ? OFFLINE : `The server answered with an error (${r.status})`);
  }
}

export async function api<T>(path: string, init?: { method?: string; body?: unknown; signal?: AbortSignal }): Promise<T> {
  let r: Response;
  try {
    r = await request(path, {
      method: init?.method ?? (init?.body === undefined ? 'GET' : 'POST'),
      headers: init?.body === undefined ? undefined : { 'content-type': 'application/json' },
      body: init?.body === undefined ? undefined : JSON.stringify(init.body),
      signal: init?.signal,
    });
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e;
    throw new ApiError(0, OFFLINE);
  }
  if (!r.ok) throw await toError(r);
  if (r.headers.get('x-apex-offline')) window.dispatchEvent(new CustomEvent('apex:offline-copy'));
  return r.json() as Promise<T>;
}

/** Reads a stream of JSON lines, one object per line. */
export async function streamLines<T>(path: string, body: unknown, onEvent: (event: T) => void, signal: AbortSignal): Promise<void> {
  let r: Response;
  try {
    r = await request(path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body), signal });
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e;
    throw new ApiError(0, OFFLINE);
  }
  if (!r.ok) throw await toError(r);
  const reader = r.body!.pipeThrough(new TextDecoderStream()).getReader();
  let rest = '';
  for (;;) {
    const { done, value } = await reader.read();
    rest += value ?? '';
    const lines = rest.split('\n');
    rest = lines.pop() ?? '';
    for (const line of lines) if (line.trim()) onEvent(JSON.parse(line) as T);
    if (done) break;
  }
  if (rest.trim()) onEvent(JSON.parse(rest) as T);
}

export const enc = encodeURIComponent;
