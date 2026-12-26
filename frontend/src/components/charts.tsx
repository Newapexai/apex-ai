import {
  CandlestickSeries,
  ColorType,
  createChart,
  createSeriesMarkers,
  CrosshairMode,
  HistogramSeries,
  LineSeries,
  LineStyle,
  LineType,
  type IChartApi,
  type ISeriesApi,
  type SeriesType,
  type Time,
  type UTCTimestamp,
} from 'lightweight-charts';
import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import type { Candles, Interval, Level, Trade } from '@/api/types';
import { big, dateTime, num, pct, price, utcDate } from '@/lib/format';
import { useUi } from '@/lib/ui-settings';
import { cx } from './ui';

/* Checked for colour-vision deficiencies against the panel colour. The order is fixed. */
export const LINES = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b'] as const;
const css = (name: string) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const at = (ts: number) => ts as UTCTimestamp;

function base(el: HTMLElement, daily: boolean): IChartApi {
  const local = (ts: number) => (daily ? utcDate(ts) : dateTime(ts));
  return createChart(el, {
    autoSize: true,
    layout: {
      background: { type: ColorType.Solid, color: 'transparent' },
      textColor: css('--soft'),
      fontFamily: "'Archivo Variable', system-ui, sans-serif",
      fontSize: 11,
      panes: { separatorColor: css('--line'), separatorHoverColor: css('--edge'), enableResize: true },
    },
    grid: { vertLines: { visible: false }, horzLines: { color: css('--line'), style: LineStyle.Solid } },
    rightPriceScale: { borderVisible: false },
    timeScale: {
      borderColor: css('--line'),
      timeVisible: !daily,
      secondsVisible: false,
      rightOffset: 3,
      // The library draws UTC. Within the day people expect their own clock.
      tickMarkFormatter: daily
        ? undefined
        : (t: Time, type: number) => {
            const d = new Date((t as number) * 1000);
            return type < 3 ? d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' }) : d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
          },
    },
    localization: { timeFormatter: (t: Time) => local(t as number) },
    crosshair: { mode: CrosshairMode.Normal, vertLine: { color: css('--edge'), labelBackgroundColor: css('--raised') }, horzLine: { color: css('--edge'), labelBackgroundColor: css('--raised') } },
    handleScroll: { vertTouchDrag: false },
  });
}

export const OVERLAYS = {
  ema: { label: 'EMA 20 / 50', lines: [['ema20', 'EMA 20'], ['ema50', 'EMA 50']] },
  sma: { label: 'SMA 50 / 200', lines: [['sma50', 'SMA 50'], ['sma200', 'SMA 200']] },
  bands: { label: 'Bollinger Bands', lines: [['bb_upper', 'Upper'], ['bb_middle', 'Middle'], ['bb_lower', 'Lower']] },
  vwap: { label: 'VWAP', lines: [['vwap', 'VWAP']] },
  volume: { label: 'Volume', lines: [] },
  rsi: { label: 'RSI', lines: [] },
  macd: { label: 'MACD', lines: [] },
  levels: { label: 'Support / resistance', lines: [] },
} as const;
export type Overlay = keyof typeof OVERLAYS;
/* Each line keeps its colour whether or not others are shown. */
const COLORS: Record<string, string> = { ema20: LINES[0], ema50: LINES[1], sma50: LINES[2], sma200: LINES[4], bb_upper: '#9887ef', bb_middle: '#9887ef', bb_lower: '#9887ef', vwap: LINES[3], rsi: LINES[0], macd: LINES[0], macd_signal: LINES[1] };

export function PriceChart({ data, interval, show, levels, height, trades }: { data: Candles; interval: Interval; show: Overlay[]; levels?: { support: Level[]; resistance: Level[] }; height: string; trades?: Trade[] }) {
  const box = useRef<HTMLDivElement>(null);
  const { ui } = useUi();
  const daily = interval === '1d' || interval === '1w';
  const [hover, setHover] = useState<number | null>(null);
  const chart = useRef<{ api: IChartApi; feed: (d: Candles, first: boolean) => void } | null>(null);
  const shown = show.join();
  const lines = useMemo(() => show.flatMap((o) => OVERLAYS[o].lines.map(([key, label]) => ({ key, label }))), [shown]); // eslint-disable-line react-hooks/exhaustive-deps
  const latest = useRef(data);
  latest.current = data;

  useEffect(() => {
    const api = base(box.current!, daily);
    const up = css('--up');
    const down = css('--down');
    const priceFormat = { type: 'custom' as const, formatter: (v: number) => price(v, ''), minMove: 1e-12 };
    const candle = api.addSeries(CandlestickSeries, { upColor: up, downColor: down, wickUpColor: up, wickDownColor: down, borderVisible: false, priceFormat });
    const feeds: ((d: Candles) => void)[] = [
      (d) => candle.setData(d.candles.map((c) => ({ time: at(c.ts), open: c.open, high: c.high, low: c.low, close: c.close }))),
    ];
    const line = (key: string, pane: number, options = {}) => {
      const s = api.addSeries(LineSeries, { color: COLORS[key], lineWidth: 2, priceLineVisible: false, lastValueVisible: false, crosshairMarkerRadius: 3, priceFormat, ...options }, pane);
      feeds.push((d) => s.setData(d.candles.flatMap((c, i) => (d.indicators[key]?.[i] == null ? [] : [{ time: at(c.ts), value: d.indicators[key]![i]! }]))));
      return s;
    };
    for (const l of lines) line(l.key, 0, l.key.startsWith('bb_') ? { lineWidth: 1 } : {});
    if (show.includes('volume')) {
      const s = api.addSeries(HistogramSeries, { priceScaleId: 'volume', priceFormat: { type: 'custom', formatter: (v: number) => big(v, '') }, priceLineVisible: false, lastValueVisible: false });
      s.priceScale().applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
      feeds.push((d) => s.setData(d.candles.flatMap((c) => (c.volume == null ? [] : [{ time: at(c.ts), value: c.volume, color: `${c.close >= c.open ? up : down}55` }]))));
    }
    let pane = 1;
    if (show.includes('rsi')) {
      const s = line('rsi', pane, { priceFormat: { type: 'custom', formatter: (v: number) => v.toFixed(0) }, autoscaleInfoProvider: () => ({ priceRange: { minValue: 10, maxValue: 90 } }) });
      for (const level of [30, 70]) s.createPriceLine({ price: level, color: css('--edge'), lineWidth: 1, lineStyle: LineStyle.Solid, axisLabelVisible: true });
      pane++;
    }
    if (show.includes('macd')) {
      const f = { type: 'custom' as const, formatter: (v: number) => (Math.abs(v) >= 100 ? v.toFixed(0) : v.toPrecision(3)) };
      const h = api.addSeries(HistogramSeries, { priceLineVisible: false, lastValueVisible: false, priceFormat: f }, pane);
      feeds.push((d) => h.setData(d.candles.flatMap((c, i) => (d.indicators.macd_hist?.[i] == null ? [] : [{ time: at(c.ts), value: d.indicators.macd_hist[i]!, color: `${d.indicators.macd_hist[i]! >= 0 ? up : down}88` }]))));
      line('macd', pane, { priceFormat: f });
      line('macd_signal', pane, { priceFormat: f });
    }
    api.panes().forEach((p, i) => p.setStretchFactor(i ? 1 : 3.4));
    if (show.includes('levels') && levels)
      for (const side of ['support', 'resistance'] as const)
        for (const l of levels[side]) candle.createPriceLine({ price: l.price, color: css('--brass'), lineWidth: 1, lineStyle: LineStyle.Solid, axisLabelVisible: true, title: `${side}, ${l.touches} touches` });
    if (trades?.length)
      createSeriesMarkers(
        candle as ISeriesApi<SeriesType>,
        trades
          .flatMap((t) => [
            { time: at(t.entry_ts), position: 'belowBar' as const, shape: 'arrowUp' as const, color: css('--ink'), text: 'Buy' },
            { time: at(t.exit_ts), position: 'aboveBar' as const, shape: 'arrowDown' as const, color: css('--brass'), text: 'Sell' },
          ])
          .sort((a, b) => a.time - b.time),
      );
    api.subscribeCrosshairMove((e) => setHover(e.time === undefined ? null : (e.time as number)));
    const feed = (d: Candles, first: boolean) => {
      for (const f of feeds) f(d);
      if (first) {
        const bars = Math.min(d.candles.length, Math.max(40, Math.round(box.current!.clientWidth / 7)));
        api.timeScale().setVisibleLogicalRange({ from: d.candles.length - bars, to: d.candles.length + 3 });
      }
    };
    feed(latest.current, true);
    chart.current = { api, feed };
    return () => {
      chart.current = null;
      api.remove();
    };
  }, [interval, daily, shown, levels, trades, ui.tone, ui.direction]); // eslint-disable-line react-hooks/exhaustive-deps

  // New data keeps the zoom and position the user chose.
  useEffect(() => chart.current?.feed(data, false), [data]);

  const i = useMemo(() => {
    if (hover === null) return data.candles.length - 1;
    const found = data.candles.findIndex((c) => c.ts === hover);
    return found < 0 ? data.candles.length - 1 : found;
  }, [hover, data]);
  const c = data.candles[i];
  const before = data.candles[i - 1];
  return (
    <div className="relative">
      {c && (
        <div className="dense pointer-events-none absolute top-1 left-1 z-10 flex max-w-[82%] flex-wrap gap-x-3 text-xs">
          <span className="text-soft">{daily ? utcDate(c.ts) : dateTime(c.ts)}</span>
          {(['open', 'high', 'low', 'close'] as const).map((k) => (
            <span key={k}>
              <span className="text-faint">{k[0]!.toUpperCase()}</span> {price(c[k], '')}
            </span>
          ))}
          {before && <span className={c.close >= before.close ? 'text-up' : 'text-down'}>{pct((c.close / before.close - 1) * 100)}</span>}
          {show.includes('volume') && c.volume != null && <span><span className="text-faint">Vol</span> {big(c.volume, '')}</span>}
          {lines.map((l) => (
            <Key key={l.key} color={COLORS[l.key]!} label={l.label} value={price(data.indicators[l.key]?.[i], '')} />
          ))}
          {show.includes('rsi') && <Key color={COLORS.rsi!} label="RSI 14" value={num(data.indicators.rsi?.[i], 1)} />}
          {show.includes('macd') && <Key color={COLORS.macd!} label="MACD" value={price(data.indicators.macd?.[i], '')} />}
          {show.includes('macd') && <Key color={COLORS.macd_signal!} label="Signal" value={price(data.indicators.macd_signal?.[i], '')} />}
        </div>
      )}
      <div ref={box} className={height} role="group" aria-label={`Price chart, ${data.candles.length} bars of ${interval}. The table below the chart holds the same figures.`} />
    </div>
  );
}

function Key({ color, label, value }: { color: string; label: string; value: ReactNode }) {
  return (
    <span className="inline-flex items-center gap-1">
      <span aria-hidden className="h-0.5 w-2.5 rounded-full" style={{ background: color }} />
      <span className="text-soft">{label}</span> {value}
    </span>
  );
}

export interface LineSet {
  label: string;
  color: string;
  data: { ts: number; value: number | null }[];
  pane?: number;
}
/** One or more lines on one scale, for example a strategy against buy and hold. */
export function LineChart({ sets, format, height = 'h-64', daily = false, className, label }: { sets: LineSet[]; format: (v: number) => string; height?: string; daily?: boolean; className?: string; label: string }) {
  const box = useRef<HTMLDivElement>(null);
  const { ui } = useUi();
  const [hover, setHover] = useState<number | null>(null);
  useEffect(() => {
    const api = base(box.current!, daily);
    for (const s of sets) {
      // The chart needs strictly rising times.
      const points = new Map(s.data.filter((p) => p.value !== null).map((p) => [Math.floor(p.ts), p.value!]));
      api
        .addSeries(LineSeries, { color: s.color, lineWidth: 2, lineType: LineType.Simple, priceLineVisible: false, lastValueVisible: false, priceFormat: { type: 'custom', formatter: format, minMove: 1e-9 } }, s.pane ?? 0)
        .setData([...points].sort((a, b) => a[0] - b[0]).map(([t, value]) => ({ time: at(t), value })));
    }
    api.panes().forEach((p, i) => p.setStretchFactor(i ? 1 : 2.6));
    api.timeScale().fitContent();
    api.subscribeCrosshairMove((e) => setHover(e.time === undefined ? null : (e.time as number)));
    return () => api.remove();
  }, [sets, format, daily, ui.tone, ui.direction]);
  const value = (s: LineSet) => (hover === null ? s.data[s.data.length - 1] : (s.data.findLast((p) => Math.floor(p.ts) <= hover) ?? s.data[0]));
  const stamp = sets[0] && value(sets[0]);
  return (
    <div className={className}>
      <div className="dense mb-1 flex flex-wrap gap-x-4 text-xs">
        <span className="text-soft">{stamp ? (daily ? utcDate(stamp.ts) : dateTime(stamp.ts)) : ''}</span>
        {sets.map((s) => {
          const v = value(s)?.value;
          return <Key key={s.label} color={s.color} label={s.label} value={v == null ? '–' : format(v)} />;
        })}
      </div>
      <div ref={box} className={height} role="group" aria-label={label} />
    </div>
  );
}

/** Where a value stands between a low and a high. */
export function RangeBar({ low, high, value, lowLabel, highLabel }: { low: number; high: number; value: number; lowLabel: string; highLabel: string }) {
  const at = Math.min(100, Math.max(0, ((value - low) / (high - low || 1)) * 100));
  return (
    <div>
      <div className="relative my-1.5 h-1 rounded-full bg-hover">
        <span className="absolute top-1/2 h-3 w-1 -translate-1/2 rounded-full bg-brass" style={{ left: `${at}%` }} />
      </div>
      <div className="dense flex justify-between text-2xs text-faint">
        <span>{lowLabel}</span>
        <span>{highLabel}</span>
      </div>
    </div>
  );
}

/** How many rose and how many fell. */
export function Breadth({ up, down, label }: { up: number; down: number; label: string }) {
  const total = up + down || 1;
  return (
    <div>
      <div className="dense mb-1 flex justify-between text-xs">
        <span className="text-up">{up} up</span>
        <span className="text-soft">{label}</span>
        <span className="text-down">{down} down</span>
      </div>
      <div className="flex h-1.5 gap-0.5" aria-hidden>
        <span className="rounded-l-full bg-up" style={{ width: `${(up / total) * 100}%` }} />
        <span className="flex-1 rounded-r-full bg-down" />
      </div>
    </div>
  );
}

/** A share between 0 and 100 on a neutral track. */
export function Meter({ value, max = 100, tone = 'bg-brass', className }: { value: number; max?: number; tone?: string; className?: string }) {
  return (
    <span aria-hidden className={cx('block h-1.5 overflow-hidden rounded-full bg-hover', className)}>
      <span className={cx('block h-full rounded-full', tone)} style={{ width: `${Math.min(100, Math.max(0, (value / max) * 100))}%` }} />
    </span>
  );
}
