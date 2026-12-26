"use client";

import { CircleAlert, CircleCheck } from "lucide-react";
import { startTransition, useActionState } from "react";
import { ActionForm } from "@/components/ui/action-form";
import { Submit } from "@/components/ui/submit";
import type { Result } from "@/lib/admin";

type Action = (previous: Result, form: FormData) => Promise<Result>;

export function Outcome({ state, done = "Saved" }: { state: Result; done?: string }) {
  return (
    <p role="status" key={state.at} className={`flex items-center gap-2 text-sm ${state.error ? "text-signal" : "text-ok"}`}>
      {state.error ? <><CircleAlert className="size-4 shrink-0" aria-hidden />{state.error}</> : state.ok && <><CircleCheck className="size-4 shrink-0" aria-hidden />{done}</>}
    </p>
  );
}

/** Form with a save button and the outcome beside it. */
export function AdminForm({ action, children, submit = "Save", done, extra, className = "grid gap-5", compact = false }: {
  action: Action; children?: React.ReactNode; submit?: string; done?: string; extra?: React.ReactNode; className?: string; compact?: boolean;
}) {
  const [state, dispatch] = useActionState(action, {});
  return (
    <ActionForm action={dispatch} className={className}>
      {children}
      <div className={`flex flex-wrap items-center gap-3 ${compact ? "" : "col-span-full"}`}>
        <Submit className={compact ? "btn btn-ghost" : "btn btn-primary"}>{submit}</Submit>
        {extra}
        <Outcome state={state} done={done} />
      </div>
    </ActionForm>
  );
}

/** A single button that runs an action, for lists. */
export function ActionButton({ action, children, confirm, className = "btn btn-ghost" }: { action: Action; children: React.ReactNode; confirm?: string; className?: string }) {
  const [state, dispatch, pending] = useActionState(action, {});
  // Not a form of its own, because it often sits inside one.
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <button type="button" disabled={pending} aria-busy={pending} className={className} onClick={() => { if (!confirm || window.confirm(confirm)) startTransition(() => dispatch(new FormData())); }}>{children}</button>
      {state.error && <Outcome state={state} />}
    </span>
  );
}
