import { ExternalLink } from 'lucide-react';
import type { Meme } from '@/api/types';
import { big, num, span } from '@/lib/format';
import { Meter } from './charts';
import { Change, Freshness, Line } from './data';
import { cx } from './ui';

export const RISK_TONE = { elevated: 'text-warn', high: 'text-bad', extreme: 'text-bad' };
export const RISK_WORD = { elevated: 'Elevated', high: 'High', extreme: 'Extreme' };
const NETWORK: Record<string, string> = { eth: 'Ethereum', ethereum: 'Ethereum', bsc: 'BNB Chain', solana: 'Solana', base: 'Base' };
export const network = (n: string) => NETWORK[n] ?? n;

/** Everything known about a token's risk: what was found, and what nobody checked. */
export function MemeRisk({ meme: m }: { meme: Meme }) {
  const p = m.pair;
  const trades = (p.buys_24h ?? 0) + (p.sells_24h ?? 0);
  return (
    <div className="space-y-3">
      <div>
        <p className="flex items-baseline justify-between">
          <span className={cx('text-md font-semibold', RISK_TONE[m.risk_level])}>{RISK_WORD[m.risk_level]} risk</span>
          <span className="dense text-sm">
            {m.risk} <span className="text-faint">of 100</span>
          </span>
        </p>
        <Meter value={m.risk} tone={m.risk_level === 'elevated' ? 'bg-warn' : 'bg-bad'} className="mt-1" />
        <p className="mt-1.5 text-xs text-soft">No token here is rated low risk. A low number means fewer warning signs were found, not that it is safe.</p>
      </div>
      {m.flags.length > 0 && (
        <section>
          <h3 className="text-xs text-soft">Warning signs</h3>
          <ul>
            {m.flags.map((f) => (
              <li key={f.key} className="border-b border-line py-1.5 last:border-0">
                <p className="flex justify-between gap-2 text-sm">
                  {f.label} <span className="dense text-faint">+{f.points}</span>
                </p>
                <p className="text-xs text-soft">{f.evidence}</p>
              </li>
            ))}
          </ul>
        </section>
      )}
      <section>
        <h3 className="text-xs text-soft">Not known</h3>
        <ul className="text-sm">
          {m.unknown.map((u) => (
            <li key={u}>{u}</li>
          ))}
        </ul>
      </section>
      <dl>
        <Line label="Network">{network(p.network)}</Line>
        <Line label="Exchange">{p.dex}</Line>
        <Line label="Liquidity">{big(p.liquidity)}</Line>
        <Line label="Market value">{big(p.market_cap)}</Line>
        <Line label="Fully diluted">{big(p.fdv)}</Line>
        <Line label="Traded in 24 h">{big(p.volume_24h)}</Line>
        <Line label="Buys and sells, 24 h">
          {trades ? `${num(p.buys_24h, 0)} / ${num(p.sells_24h, 0)}` : '–'}
        </Line>
        <Line label="1 h, 6 h">
          <Change value={p.change_1h} /> <Change value={p.change_6h} className="ml-2" />
        </Line>
        <Line label="Pool age">{p.created_at ? span(Date.now() / 1000 - p.created_at) : 'unknown'}</Line>
        <Line label="Holders">{num(m.holders?.holders, 0)}</Line>
        <Line label="Held by the top 10">{m.holders?.top10_pct == null ? 'unknown' : `${num(m.holders.top10_pct, 0)}%`}</Line>
      </dl>
      <div className="text-xs">
        <p className="text-soft">Token address</p>
        <p className="dense break-all select-all">{p.base_address}</p>
        {p.url && (
          <a href={p.url} target="_blank" rel="noreferrer noopener" className="mt-1 inline-flex items-center gap-1 text-soft underline decoration-edge underline-offset-2 hover:text-ink">
            View on DexScreener <ExternalLink size={11} aria-hidden />
          </a>
        )}
      </div>
      <Freshness of={m.provenance} />
    </div>
  );
}
