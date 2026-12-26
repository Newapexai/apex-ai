import { useEffect, useRef, useState } from 'react';
import { api } from '@/api/client';
import { Notice } from '@/components/data';
import { Button, Field } from '@/components/ui';
import { Mark } from './Shell';

/** Shown on a device that is not paired yet. The QR code on the PC opens this page with the code filled in. */
export function Pair({ onPaired }: { onPaired: () => void }) {
  const [code, setCode] = useState(() => decodeURIComponent(location.hash.slice(1)));
  const [name, setName] = useState(() => (/iPhone/.test(navigator.userAgent) ? 'iPhone' : /iPad|Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1 ? 'iPad' : /Android/.test(navigator.userAgent) ? 'Android phone' : 'Browser'));
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    document.title = 'Pair this device · APEX AI';
    // The code must not stay in the address bar or the history.
    if (location.hash) history.replaceState(null, '', '/');
  }, []);
  const submit = async () => {
    setBusy(true);
    setError('');
    try {
      await api('access/pair', { body: { code, name } });
      onPaired();
    } catch (e) {
      setError((e as Error).message);
      input.current?.focus();
    } finally {
      setBusy(false);
    }
  };
  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center gap-5 p-5">
      <div>
        <p className="wide mb-4 flex items-center gap-2 font-bold">
          <Mark /> APEX AI
        </p>
        <h1 className="text-xl">Pair this device</h1>
        <p className="mt-1 text-sm text-soft">On the PC, open APEX AI and go to Settings, Devices. Create a code and enter it here. It works once and for ten minutes.</p>
      </div>
      <form className="space-y-4" onSubmit={(e) => (e.preventDefault(), void submit())}>
        <Field label="Code">
          {(f) => (
            <input {...f} ref={input} autoFocus={!code} required autoCapitalize="characters" autoComplete="one-time-code" autoCorrect="off" spellCheck={false} placeholder="ABCD-2345" className="field wide text-center tracking-widest uppercase" value={code} onChange={(e) => setCode(e.target.value)} />
          )}
        </Field>
        <Field label="Name of this device">{(f) => <input {...f} maxLength={60} className="field" value={name} onChange={(e) => setName(e.target.value)} />}</Field>
        {error && <Notice tone="warn">{error}</Notice>}
        <Button type="submit" tone="primary" className="w-full" busy={busy}>
          Pair device
        </Button>
      </form>
    </main>
  );
}
