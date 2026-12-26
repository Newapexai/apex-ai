"use client";

import { AreaSeries, CandlestickSeries, ColorType, createChart, HistogramSeries, type IChartApi, type UTCTimestamp } from "lightweight-charts";
import { useEffect, useRef, useState } from "react";
import { count, price, when } from "@/lib/format";

const UP = "#199e70", DOWN = "#e66767", SURFACE = "#12151b";
const base = (el: HTMLElement) => createChart(el, {
  autoSize: true, layout: { background: { type: ColorType.Solid, color: SURFACE }, textColor: "#9aa2b1", fontSize: 11, panes: { separatorColor: "#262b35", enableResize: false } },
  grid: { vertLines: { visible: false }, horzLines: { color: "#1d222b" } }, rightPriceScale: { borderVisible: false }, timeScale: { borderVisible: false, timeVisible: true },
});

export function Candles({ rows }: { rows: number[][] }) {
  const box = useRef<HTMLDivElement>(null), [at, setAt] = useState<number[] | null>(null);
  useEffect(() => {
    if (!box.current) return;
    const chart: IChartApi = base(box.current), rowsAt = new Map(rows.map((r) => [r[0], r]));
    // Rising candles are hollow, so the direction can be read without telling red from green.
    const c = chart.addSeries(CandlestickSeries, { upColor: SURFACE, borderUpColor: UP, wickUpColor: UP, downColor: DOWN, borderDownColor: DOWN, wickDownColor: DOWN, priceFormat: { type: "custom", minMove: 1e-14, formatter: price } });
    c.setData(rows.map(([t, open, high, low, close]) => ({ time: t as UTCTimestamp, open, high, low, close })));
    const v = chart.addSeries(HistogramSeries, { priceFormat: { type: "volume" }, color: "#39414f", lastValueVisible: false, priceLineVisible: false }, 1);
    v.setData(rows.map((r) => ({ time: r[0] as UTCTimestamp, value: r[5] })));
    chart.panes()[1]?.setHeight(64);
    chart.timeScale().fitContent();
    chart.subscribeCrosshairMove((p) => setAt((p.time && rowsAt.get(p.time as number)) || null));
    return () => chart.remove();
  }, [rows]);
  const r = at ?? rows[rows.length - 1];
  return (
    <div>
      <div className="num mb-2 flex min-h-5 flex-wrap gap-x-4 text-[12.5px] text-dim">{r && <><span>{when(r[0])}</span><span>Open {price(r[1])}</span><span>High {price(r[2])}</span><span>Low {price(r[3])}</span><span>Close {price(r[4])}</span><span>Volume ${count(r[5])}</span></>}</div>
      <div ref={box} className="h-80 w-full" role="img" aria-label={`Price chart with ${rows.length} candles`} />
    </div>
  );
}

export function Curve({ points, unit = "SOL" }: { points: [number, number][]; unit?: string }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!box.current) return;
    const chart = base(box.current);
    const s = chart.addSeries(AreaSeries, { lineColor: "#338ced", lineWidth: 2, topColor: "rgba(51,140,237,.18)", bottomColor: "rgba(51,140,237,0)", priceFormat: { type: "custom", minMove: 1e-6, formatter: (x: number) => `${x.toFixed(4)} ${unit}` } });
    const last = new Map<number, number>();
    points.forEach(([t, v]) => last.set(Math.floor(t), v));                 // two results in one second would be refused
    s.setData([...last].sort((a, b) => a[0] - b[0]).map(([time, value]) => ({ time: time as UTCTimestamp, value })));
    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [points, unit]);
  return <div ref={box} className="h-56 w-full" role="img" aria-label={`Result over time, now ${points.at(-1)?.[1].toFixed(4) ?? 0} ${unit}`} />;
}

/** Horizontal bars for values from 0 to 100. Every bar has its number beside it. */
export function Bars({ rows }: { rows: { label: string; value: number | null; note?: string }[] }) {
  return (
    <dl className="grid grid-cols-[max-content_1fr_max-content] items-center gap-x-3 gap-y-2">
      {rows.map((r) => (
        <div key={r.label} className="contents"><dt className="text-dim">{r.label}</dt>
          <dd aria-hidden className="h-2 overflow-hidden rounded-r bg-raised">{r.value != null && <div className="h-full rounded-r bg-[#338ced]" style={{ width: `${Math.max(r.value, 1)}%` }} />}</dd>
          <dd className="num text-right">{r.value == null ? <span className="text-faint">no data</span> : r.value.toFixed(0)}{r.note && <span className="ml-2 text-faint">{r.note}</span>}</dd></div>
      ))}
    </dl>
  );
}
