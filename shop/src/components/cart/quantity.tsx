"use client";

import { Minus, Plus } from "lucide-react";
import { useI18n } from "@/i18n/client";

export function Quantity({ value, max, onChange, name }: { value: number; max: number; onChange: (value: number) => void; name?: string }) {
  const { t } = useI18n();
  const p = t.product;
  const suffix = name ? `: ${name}` : "";
  const button = "grid size-11 place-items-center transition-colors hover:bg-white/8 disabled:opacity-40 focus-visible:-outline-offset-2";
  return (
    <div role="group" aria-label={`${p.quantity}${suffix}`} className="inline-flex items-center rounded-md border border-line-strong">
      <button type="button" className={button} aria-label={`${p.decrease}${suffix}`} disabled={value <= 1} onClick={() => onChange(value - 1)}><Minus className="size-4" aria-hidden /></button>
      <span className="num min-w-8 text-center text-xl" aria-live="polite">{value}</span>
      <button type="button" className={button} aria-label={`${p.increase}${suffix}`} disabled={value >= max} onClick={() => onChange(value + 1)}><Plus className="size-4" aria-hidden /></button>
    </div>
  );
}
