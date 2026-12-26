"use client";

import type { Exits } from "@/lib/types";
import { useMe } from "./session";
import { Button, NumberField, Toggle } from "./ui";

export function ExitFields({ value: x, set }: { value: Exits; set: (v: Exits) => void }) {
  const { has } = useMe(), advanced = has("advanced_trading"), put = (c: Partial<Exits>) => set({ ...x, ...c });
  const step = (i: number, c: Partial<Exits["take_profit"][number]>) => put({ take_profit: x.take_profit.map((s, j) => (j === i ? { ...s, ...c } : s)) });
  return (
    <div className="space-y-5">
      <fieldset><legend className="mb-2 font-medium">Take-profit steps</legend>
        <div className="space-y-2">{x.take_profit.map((s, i) => <div key={i} className="grid grid-cols-[1fr_1fr_auto] items-end gap-3"><NumberField label="At a gain of" unit="%" value={s.gain_pct} set={(v) => step(i, { gain_pct: v ?? 0 })} /><NumberField label="Sell of what is left" unit="%" value={s.sell_pct} set={(v) => step(i, { sell_pct: v ?? 0 })} /><Button run={() => put({ take_profit: x.take_profit.filter((_, j) => j !== i) })} aria-label={`Remove step ${i + 1}`}>✕</Button></div>)}</div>
        <div className="mt-2">{x.take_profit.length < (advanced ? 6 : 2) ? <Button small run={() => put({ take_profit: [...x.take_profit, { gain_pct: (x.take_profit.at(-1)?.gain_pct ?? 20) + 50, sell_pct: 100 }] })}>Add step</Button> : !advanced && <span className="text-[12.5px] text-faint">More than two steps are part of Elite.</span>}</div>
      </fieldset>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
        <NumberField label="Stop-loss" unit="%" optional value={x.stop_loss_pct} set={(v) => put({ stop_loss_pct: v })} hint="Loss at which everything is sold" />
        <NumberField label="Trailing stop" unit="%" optional value={x.trailing_pct} set={(v) => put({ trailing_pct: v })} hint="Distance from the highest value" />
        <NumberField label="Trailing starts at" unit="%" value={x.trailing_start_pct} set={(v) => put({ trailing_start_pct: v ?? 0 })} hint="Gain from which it follows" />
        <NumberField label="Longest holding time" unit="min" optional value={x.max_hold_min} set={(v) => put({ max_hold_min: v })} />
        <NumberField label="Liquidity loss" unit="%" optional value={x.liquidity_drop_pct} set={(v) => put({ liquidity_drop_pct: v })} hint="Sell when the pool shrinks by this" />
        {advanced && <NumberField label="Sell below AI score" optional value={x.ai_exit_below} set={(v) => put({ ai_exit_below: v })} />}
      </div>
      <Toggle on={x.exit_on_danger} set={(v) => put({ exit_on_danger: v })} label="Sell when a critical security warning appears" />
    </div>
  );
}
