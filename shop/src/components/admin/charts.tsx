"use client";

import { useId, useState } from "react";

const BAR = "#338ced";
const english = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 0 });
/** Thousands are spaced as in the rest of the shop: 13 900. */
const number = { format: (n: number) => english.format(n).replaceAll(",", "\u00a0") };
const compact = (n: number) => (n >= 1_000_000 ? `${+(n / 1_000_000).toFixed(1)}M` : n >= 10_000 ? `${+(n / 1000).toFixed(1)}K` : number.format(n));

/** Rounds the axis up to 1, 2, 2.5 or 5 times a power of ten, in four steps. */
function axis(max: number): number[] {
  const step = Math.max(max, 1) / 4;
  const power = 10 ** Math.floor(Math.log10(step));
  const nice = [1, 2, 2.5, 5, 10].find((m) => m * power >= step)! * power;
  return [0, 1, 2, 3, 4].map((i) => i * nice);
}

export type Point = { label: string; long: string; revenue: number; orders: number };

/** Revenue over time. Arrow keys move through the columns; the table below holds every value. */
export function RevenueChart({ points, unit }: { points: Point[]; unit: string }) {
  const [active, setActive] = useState<number | null>(null);
  const id = useId();
  const ticks = axis(Math.max(...points.map((p) => p.revenue)));
  const top = ticks[4];
  const every = Math.ceil(points.length / 8);
  const shown = active === null ? null : points[active];
  const move = (event: React.KeyboardEvent) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!step) return;
    event.preventDefault();
    setActive((n) => Math.min(Math.max((n ?? (step > 0 ? -1 : points.length)) + step, 0), points.length - 1));
  };
  return (
    <figure>
      <div className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3">
        <div aria-hidden className="relative h-56 text-xs text-fog tabular-nums">
          <span className="invisible">{compact(top)}</span>
          {ticks.map((tick) => <span key={tick} className="absolute right-0 translate-y-1/2" style={{ bottom: `${(tick / top) * 100}%` }}>{compact(tick)}</span>)}
        </div>
        <div tabIndex={0} role="group" aria-label={`Revenue per ${unit}, chart. Use the left and right arrow keys.`} aria-describedby={`${id}-now`} onKeyDown={move} onBlur={() => setActive(null)} onPointerLeave={() => setActive(null)} className="relative h-56">
          {ticks.map((tick) => <span key={tick} aria-hidden className={`absolute inset-x-0 h-px ${tick === 0 ? "bg-line-strong" : "bg-line"}`} style={{ bottom: `${(tick / top) * 100}%` }} />)}
          <div className="absolute inset-0 flex">
            {points.map((p, i) => (
              <div key={p.long} onPointerEnter={() => setActive(i)} onPointerDown={() => setActive(i)} className="flex h-full min-w-0 flex-1 items-end justify-center px-px">
                <div style={{ height: `${(p.revenue / top) * 100}%`, backgroundColor: BAR }} className={`w-full max-w-6 rounded-t-[4px] transition-opacity ${active !== null && active !== i ? "opacity-45" : ""} ${p.revenue > 0 ? "min-h-[2px]" : ""}`} />
              </div>
            ))}
          </div>
          {shown && active !== null && (
            <div aria-hidden className="pointer-events-none absolute top-0 z-10 rounded-md border border-line-strong bg-slate px-3 py-2 text-sm whitespace-nowrap shadow-lg"
              style={active < points.length / 2 ? { left: `${((active + 1) / points.length) * 100}%`, marginLeft: 6 } : { right: `${(1 - active / points.length) * 100}%`, marginRight: 6 }}>
              <p className="text-base font-semibold">{number.format(shown.revenue)} MDL</p>
              <p className="text-mist">{shown.orders} {shown.orders === 1 ? "order" : "orders"}</p>
              <p className="text-fog">{shown.long}</p>
            </div>
          )}
        </div>
        <span />
        <div aria-hidden className="mt-2 flex text-xs text-fog">
          {points.map((p, i) => <span key={p.long} className="min-w-0 flex-1 text-center whitespace-nowrap">{i % every === 0 && <span className={`-mx-8 inline-block ${(i / every) % 2 ? "max-sm:hidden" : ""}`}>{p.label}</span>}</span>)}
        </div>
      </div>
      <p id={`${id}-now`} role="status" className="sr-only">{shown && `${shown.long}: ${number.format(shown.revenue)} MDL, ${shown.orders} orders`}</p>
      <details className="mt-4 text-sm">
        <summary className="cursor-pointer text-mist hover:text-white">Show as table</summary>
        <div className="mt-3 max-h-72 overflow-y-auto" tabIndex={0} role="region" aria-label="Revenue table">
          <table className="w-full max-w-md [&_td]:py-1.5 [&_th]:py-1.5">
            <thead><tr className="text-left text-fog"><th scope="col" className="font-normal">{unit === "day" ? "Day" : "Month"}</th><th scope="col" className="text-right font-normal">Revenue, MDL</th><th scope="col" className="text-right font-normal">Orders</th></tr></thead>
            <tbody>{points.map((p) => <tr key={p.long} className="border-t border-line"><td>{p.long}</td><td className="text-right tabular-nums">{number.format(p.revenue)}</td><td className="text-right tabular-nums">{p.orders}</td></tr>)}</tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}

/** Amounts per name, longest first. Every bar carries its value, so nothing hides behind the pointer. */
export function BarList({ rows, format = "MDL" }: { rows: { label: string; value: number; note?: string; href?: string }[]; format?: string }) {
  const max = Math.max(...rows.map((r) => r.value), 1);
  return (
    <ul className="space-y-4">
      {rows.map((r) => (
        <li key={r.label} title={r.note && `${r.label}: ${r.note}`}>
          <div className="flex justify-between gap-4 text-[0.9375rem]"><span className="min-w-0 truncate">{r.label}</span><span className="shrink-0 font-medium">{number.format(r.value)}{format && ` ${format}`}</span></div>
          <div className="mt-1.5 flex h-2"><div className="rounded-r-[4px]" style={{ width: `${(r.value / max) * 100}%`, backgroundColor: BAR }} /></div>
          {r.note && <p className="mt-1 text-sm text-fog">{r.note}</p>}
        </li>
      ))}
    </ul>
  );
}
