import { Check } from "lucide-react";
import type { Dictionary } from "@/i18n";
import type { Enums } from "@/lib/supabase/database.types";

type Status = Enums<"order_status">;

/** The road an order takes. Cancelled and returned orders show only that. */
export function OrderProgress({ status, pickup, t }: { status: Status; pickup: boolean; t: Dictionary }) {
  if (status === "cancelled" || status === "returned") return <p className="num text-4xl text-signal">{t.order.statuses[status]}</p>;
  const steps: Status[] = ["pending", "confirmed", "processing", pickup ? "ready_for_pickup" : "shipped", "delivered"];
  const current = steps.indexOf(status);
  return (
    <ol className="grid gap-y-3 sm:grid-cols-5">
      {steps.map((step, i) => (
        <li key={step} aria-current={i === current ? "step" : undefined} className={`flex items-center gap-3 sm:flex-col sm:items-start ${i <= current ? "text-white" : "text-fog"}`}>
          <span className="flex items-center sm:w-full">
            <span aria-hidden className={`grid size-7 shrink-0 place-items-center rounded-full border ${i <= current ? "border-white bg-white text-ink" : "border-line-strong"}`}>{i <= current && <Check className="size-4" />}</span>
            <span aria-hidden className={`hidden h-0.5 flex-1 sm:block ${i === steps.length - 1 ? "opacity-0" : i < current ? "bg-white" : "bg-line"}`} />
          </span>
          <span className={`text-[0.9375rem] ${i === current ? "font-semibold" : ""}`}>{t.order.statuses[step]}</span>
        </li>
      ))}
    </ol>
  );
}
