import { useQueryClient } from '@tanstack/react-query';
import { useRef, useState } from 'react';
import { api } from '@/api/client';
import { useStatus } from '@/api/hooks';
import { Notice } from '@/components/data';
import { Button, Field, useConfirm, useToast } from '@/components/ui';

/** Settings of the phone edition: the account and the lists live in this browser, so the user can take them along as text. */
export function YourData() {
  const status = useStatus().data?.phone;
  const client = useQueryClient();
  const toast = useToast();
  const [confirm, dialog] = useConfirm();
  const [text, setText] = useState('');
  const [error, setError] = useState('');
  const box = useRef<HTMLTextAreaElement>(null);
  const copy = async () => {
    const { text: all } = await api<{ text: string }>('phone/backup');
    setText(all);
    setError('');
    try {
      await navigator.clipboard.writeText(all);
      toast({ title: 'Backup copied', body: 'Paste it into a note to keep it.' });
    } catch {
      // Not every place that shows this page allows copying. The text can still be copied by hand.
      setTimeout(() => (box.current?.focus(), box.current?.select()), 50);
      toast({ title: 'The backup is in the text field', body: 'Select it and copy it.' });
    }
  };
  // The text stays after erasing, because it may be the only backup.
  const act = (path: string, body: object, title: string) =>
    api(path, { method: 'POST', body })
      .then(() => (path === 'phone/restore' && setText(''), setError(''), toast({ title }), client.invalidateQueries()))
      .catch((e: Error) => setError(e.message));
  return (
    <div className="space-y-3">
      <p className="max-w-[70ch] text-sm text-soft">Your paper account, watchlists, alerts, forecasts, backtests and questions are stored in this app on this phone.{' '}
        {status?.copy === 'on'
          ? 'A second, private copy is kept with this page in your Claude account, so they come back when the phone deletes its browser data. Backtests are only on this phone.'
          : 'Nobody else receives them. The phone deletes them together with its browser data, so copy a backup now and then.'}
      </p>
      {status && !status.keeps && status.copy !== 'on' && <Notice tone="warn">This browser does not let the app store anything. Your data is lost when you close the page.</Notice>}
      <Button tone="primary" onClick={() => void copy()}>
        Copy a backup
      </Button>
      <Field label="Backup text" help="To restore, paste a backup here.">
        {(f) => <textarea {...f} ref={box} rows={4} spellCheck={false} autoCapitalize="off" className="field h-auto py-2 text-xs" value={text} onChange={(e) => setText(e.target.value)} />}
      </Field>
      {error && <Notice tone="warn">{error}</Notice>}
      <div className="flex flex-wrap gap-2">
        <Button disabled={!text.trim()} onClick={() => confirm({ title: 'Restore this backup?', text: 'It replaces the account, lists and alerts that are in the app now.', action: 'Restore', run: () => void act('phone/restore', { text }, 'Backup restored') })}>
          Restore
        </Button>
        <Button tone="quiet" onClick={() => confirm({ title: 'Erase everything?', text: 'The paper account, watchlists, alerts, forecasts and questions are deleted from this phone and from the second copy, if there is one. Copy a backup first if you want to keep them.', action: 'Erase', run: () => void act('phone/erase', {}, 'Everything is erased') })}>
          Erase everything
        </Button>
      </div>
      {dialog}
    </div>
  );
}
