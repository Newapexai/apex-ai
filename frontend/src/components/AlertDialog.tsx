import { useState } from 'react';
import { api } from '@/api/client';
import { useAction, useStatus } from '@/api/hooks';
import type { Alert, AlertKind, Asset } from '@/api/types';
import { price as fmt } from '@/lib/format';
import { AssetSearch } from './SearchDialog';
import { Notice } from './data';
import { Button, Dialog, Field, Switch, useToast } from './ui';

const KINDS: Record<AlertKind, { label: string; value?: string; help?: string; start?: string }> = {
  price_above: { label: 'Price rises to', value: 'Price in USD' },
  price_below: { label: 'Price falls to', value: 'Price in USD' },
  change_24h: { label: '24 h move is at least', value: 'Move in %, up or down', start: '5' },
  volume_ratio: { label: 'Volume is unusually high', value: 'Times the 20-day average', start: '2' },
  volatility: { label: 'Volatility is high', value: 'Average daily range in % of the price', start: '6' },
  news: { label: 'News appears' },
  scanner_score: { label: 'Scanner score is at least', value: 'Score from 0 to 100', start: '60' },
};

export function AlertDialog({ asset: given, current, onClose }: { asset?: Asset; current?: number; onClose: () => void }) {
  const [asset, setAsset] = useState(given);
  const [kind, setKind] = useState<AlertKind>('price_above');
  const [value, setValue] = useState('');
  const [keyword, setKeyword] = useState('');
  const [repeat, setRepeat] = useState(false);
  const [cooldown, setCooldown] = useState('3600');
  const toast = useToast();
  const create = useAction<object, Alert>((body) => api('alerts', { body }), ['alerts']);
  const spec = KINDS[kind];
  const phone = useStatus().data?.phone;
  const optional = kind === 'news' || kind === 'scanner_score';
  return (
    <Dialog title="New alert" onClose={onClose}>
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          create.mutate(
            { kind, asset_id: asset?.id ?? null, threshold: spec.value ? Number(value.replaceAll(',', '')) || null : null, keyword: kind === 'news' ? keyword || null : null, repeat, cooldown_s: Number(cooldown) },
            {
              onSuccess: (a) => {
                toast({ title: 'Alert is on', body: a.already_true ? 'The condition is already true. The alert fires the next time it becomes true.' : undefined, link: '/watchlists' });
                onClose();
              },
            },
          );
        }}
      >
        <Field label={`Asset${optional ? ' (optional)' : ''}`}>
          {(f) =>
            asset ? (
              <div className="flex items-center justify-between rounded-md bg-ground px-3 py-1.5 text-sm">
                <span>
                  <strong>{asset.symbol}</strong> <span className="text-soft">{asset.name}</span>
                </span>
                <Button tone="quiet" onClick={() => setAsset(undefined)}>
                  Change
                </Button>
              </div>
            ) : (
              <AssetSearch id={f.id} onPick={setAsset} />
            )
          }
        </Field>
        <Field label="When">
          {(f) => (
            <select {...f} className="field" value={kind} onChange={(e) => (setKind(e.target.value as AlertKind), setValue(KINDS[e.target.value as AlertKind].start ?? ''))}>
              {Object.entries(KINDS).map(([k, v]) => (
                <option key={k} value={k}>
                  {v.label}
                </option>
              ))}
            </select>
          )}
        </Field>
        {spec.value && (
          <Field label={spec.value} help={kind.startsWith('price') && current ? `Now ${fmt(current)}` : undefined}>
            {(f) => <input {...f} required inputMode="decimal" autoComplete="off" className="field" value={value} onChange={(e) => setValue(e.target.value)} />}
          </Field>
        )}
        {kind === 'news' && (
          <Field label={asset ? 'Word in the headline (optional)' : 'Word in the headline'}>
            {(f) => <input {...f} className="field" maxLength={80} value={keyword} onChange={(e) => setKeyword(e.target.value)} />}
          </Field>
        )}
        <Switch label="Repeat" help={repeat ? 'Fires each time the condition becomes true again.' : 'Fires once, then switches itself off.'} checked={repeat} onChange={setRepeat} />
        {repeat && (
          <Field label="Pause between two notifications">
            {(f) => (
              <select {...f} className="field" value={cooldown} onChange={(e) => setCooldown(e.target.value)}>
                {[
                  ['900', '15 minutes'],
                  ['3600', '1 hour'],
                  ['14400', '4 hours'],
                  ['86400', '1 day'],
                ].map(([v, t]) => (
                  <option key={v} value={v}>
                    {t}
                  </option>
                ))}
              </select>
            )}
          </Field>
        )}
        {phone && <p className="text-xs text-soft">{phone.live ? 'Alerts are checked while the app is open.' : 'This page shows saved data. An alert can only fire when the app has newer prices.'}</p>}
        {create.error && <Notice tone="warn">{create.error.message}</Notice>}
        <Button type="submit" tone="primary" className="w-full" busy={create.isPending}>
          Create alert
        </Button>
      </form>
    </Dialog>
  );
}
