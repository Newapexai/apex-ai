import { useState } from 'react';
import type { Snapshot } from '@/api/types';
import { num, pct, price as fmt } from '@/lib/format';
import { Line } from './data';
import { Field } from './ui';

const clean = (v: number) => String(Number(v.toPrecision(6)));

/** The distance to a stop against the distance to a target. Pure arithmetic, recomputed as you type. */
export function RiskReward({ price, snapshot }: { price: number; snapshot?: Snapshot }) {
  const atr = (snapshot?.atr14 as number | null | undefined) ?? price * 0.05;
  const [typed, setTyped] = useState<{ entry?: string; stop?: string; target?: string }>({});
  const text = { entry: typed.entry ?? clean(price), stop: typed.stop ?? clean(Math.max(price - 2 * atr, price * 0.05)), target: typed.target ?? clean(price + 4 * atr) };
  const [entry, stop, target] = [Number(text.entry), Number(text.stop), Number(text.target)];
  const risk = entry - stop;
  const reward = target - entry;
  const valid = entry > 0 && stop > 0 && target > 0 && risk * reward > 0;
  const ratio = reward / risk;
  return (
    <div>
      <div className="grid grid-cols-3 gap-2">
        {(['entry', 'stop', 'target'] as const).map((k) => (
          <Field key={k} label={{ entry: 'Entry', stop: 'Stop', target: 'Target' }[k]}>
            {(f) => <input {...f} inputMode="decimal" className="field dense" value={text[k]} onChange={(e) => setTyped({ ...typed, [k]: e.target.value })} />}
          </Field>
        ))}
      </div>
      {valid ? (
        <dl className="mt-2">
          <Line label="Reward for each unit of risk">
            <strong>{num(ratio)}</strong>
          </Line>
          <Line label="Loss at the stop">{pct((-Math.abs(risk) / entry) * 100)}</Line>
          <Line label="Gain at the target">{pct((Math.abs(reward) / entry) * 100)}</Line>
          <Line label="Must be right at least" title="Share of winning trades needed to break even, without fees">
            {pct(100 / (1 + ratio), false, 0)} of the time
          </Line>
        </dl>
      ) : (
        <p className="mt-2 text-sm text-soft">The entry has to lie between stop and target.</p>
      )}
      <p className="mt-2 text-2xs text-faint">{typed.stop || typed.target ? 'Before fees and slippage.' : `Starts with a stop 2 and a target 4 average ranges away (one is ${fmt(atr)}). Before fees and slippage.`}</p>
    </div>
  );
}
