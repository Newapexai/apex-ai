"use client";

import { useActionState, useEffect, useRef } from "react";
import { ActionForm } from "@/components/ui/action-form";
import { Submit } from "@/components/ui/submit";
import { adjustStock } from "@/lib/actions/admin/shop";
import { Outcome } from "./form";

export function StockForm({ variantId, label }: { variantId: string; label: string }) {
  const [state, dispatch] = useActionState(adjustStock.bind(null, variantId), {});
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (state.ok) box.current?.querySelector("form")?.reset();
  }, [state]);
  return (
    <div ref={box}>
      <ActionForm action={dispatch} className="flex items-center gap-2">
        <input name="delta" type="number" step="1" required placeholder="+5" aria-label={`Change for ${label}`} className="field w-24" />
        <input name="reason" required maxLength={200} placeholder="Delivery, count, damage" aria-label={`Reason for ${label}`} className="field w-56" />
        <Submit className="btn btn-ghost">Apply</Submit>
      </ActionForm>
      {(state.ok || state.error) && <div className="mt-1.5"><Outcome state={state} /></div>}
    </div>
  );
}
