import { useId } from 'react';

/** A small line without axes. It shows shape only, so the figures always stand next to it. */
export function Sparkline({ data, width = 96, height = 28, fill, change, className }: { data: number[]; width?: number; height?: number; fill?: boolean; change?: number | null; className?: string }) {
  const id = useId();
  if (data.length < 2) return <span className="text-xs text-faint">–</span>;
  const low = Math.min(...data);
  const range = Math.max(...data) - low || 1;
  const x = (i: number) => (i / (data.length - 1)) * width;
  const y = (v: number) => height - 2 - ((v - low) / range) * (height - 4);
  const path = data.map((v, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join('');
  /* A day's change counts from the previous close, not from the first point. The colour follows the figure next to it. */
  const up = change != null ? change >= 0 : data[data.length - 1]! >= data[0]!;
  return (
    <svg viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" aria-hidden className={className ?? 'inline-block align-middle'} style={{ width: className ? undefined : width, height: className ? undefined : height, color: up ? 'var(--up)' : 'var(--down)' }}>
      {fill && (
        <>
          <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="currentColor" stopOpacity=".16" />
            <stop offset="1" stopColor="currentColor" stopOpacity="0" />
          </linearGradient>
          <path d={`${path}V${height}H0Z`} fill={`url(#${id})`} />
        </>
      )}
      <path d={path} fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}
