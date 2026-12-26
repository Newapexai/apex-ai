import type { Asset } from '@/api/types';

/** Blue for moving together, orange for moving apart, grey near zero. Each cell also shows its figure. */
function shade(v: number): string {
  const strength = Math.min(1, Math.abs(v));
  return `color-mix(in oklab, ${v >= 0 ? '#338ced' : '#e76624'} ${Math.round(strength * 62)}%, var(--raised))`;
}

export function CorrelationTable({ assets, matrix, note, missing = [] }: { assets: Asset[]; matrix: (number | null)[][]; note: string; missing?: string[] }) {
  return (
    <div>
      <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Correlation table">
        <table className="dense w-full border-separate border-spacing-0.5 text-center text-xs">
          <thead>
            <tr>
              <td />
              {assets.map((a) => (
                <th key={a.id} scope="col" className="pb-0.5 font-medium text-soft">
                  {a.symbol}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {assets.map((a, i) => (
              <tr key={a.id}>
                <th scope="row" className="pr-1.5 text-right font-medium text-soft">
                  {a.symbol}
                </th>
                {matrix[i]!.map((v, j) => (
                  <td key={j} className="h-7 min-w-10 rounded-sm" style={{ background: v === null || i === j ? 'transparent' : shade(v) }} title={`${a.symbol} and ${assets[j]!.symbol}: ${v === null ? 'not enough shared days' : v.toFixed(2)}`}>
                    {i === j ? <span className="text-faint">·</span> : v === null ? '–' : v.toFixed(2).replace('-', '−')}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {missing.length > 0 && <p className="mt-1.5 text-xs text-soft">Not available right now: {missing.join(', ')}.</p>}
      <p className="mt-1.5 text-2xs text-faint">1 means always together, 0 unrelated, −1 always opposite. {note}.</p>
    </div>
  );
}
