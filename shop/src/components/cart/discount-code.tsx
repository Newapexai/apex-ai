"use client";

import { Tag, X } from "lucide-react";
import { useId, useState } from "react";
import { useI18n } from "@/i18n/client";
import { fill } from "@/i18n/config";
import type { Quote } from "@/lib/cart-types";
import { cart, useDiscountCode } from "@/lib/client/store";
import { formatMdl } from "@/lib/format";

export function DiscountCode({ quote }: { quote: Quote | null }) {
  const { t, locale } = useI18n();
  const c = t.cart;
  const code = useDiscountCode();
  const [input, setInput] = useState("");
  const id = useId();
  const discount = quote?.discount && quote.discount.code === code ? quote.discount : null;
  const error = discount?.error ? fill(c.codeErrors[discount.error], { min: formatMdl(Number(discount.min_subtotal ?? 0), locale) }) : "";

  if (code && discount && !discount.error) {
    return (
      <p className="flex items-center gap-2 rounded-md bg-slate py-1 pr-1 pl-3 text-[0.9375rem]">
        <Tag className="size-4 shrink-0" aria-hidden /><span className="mr-auto">{fill(c.codeApplied, { code })}</span>
        <button type="button" onClick={() => cart.setCode("")} aria-label={c.removeCode} className="grid size-10 place-items-center rounded-md hover:bg-white/8"><X className="size-4" aria-hidden /></button>
      </p>
    );
  }
  const apply = () => input.trim() && cart.setCode(input.trim().toUpperCase());
  // Not a <form>: at checkout this sits inside the order form.
  return (
    <div role="group" aria-label={c.code}>
      <label htmlFor={id} className="label">{c.code}</label>
      <div className="flex gap-2">
        <input id={id} value={input} onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); apply(); } }} onChange={(event) => setInput(event.target.value)} maxLength={32} autoComplete="off" autoCapitalize="characters" aria-invalid={!!error} aria-describedby={error ? `${id}-error` : undefined} className="field min-w-0 uppercase" />
        <button type="button" onClick={apply} disabled={!input.trim()} className="btn btn-ghost">{c.apply}</button>
      </div>
      {error && <p id={`${id}-error`} role="alert" className="mt-2 text-sm text-signal">{discount!.code}: {error}</p>}
    </div>
  );
}
