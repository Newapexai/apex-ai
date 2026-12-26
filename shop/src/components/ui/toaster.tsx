"use client";

import { Check, CircleAlert, X } from "lucide-react";
import Link from "next/link";
import { useI18n } from "@/i18n/client";
import { dismissToast, useToast } from "@/lib/client/toast";

export function Toaster() {
  const { t } = useI18n();
  const toast = useToast();
  return (
    <div role="status" aria-live="polite" className="pointer-events-none fixed inset-x-0 top-20 z-50 flex justify-center px-4 sm:justify-end sm:px-8">
      {toast && (
        <div key={toast.id} className="animate-rise pointer-events-auto flex max-w-md items-center gap-3 rounded-md bg-white py-2 pr-1 pl-4 text-ink shadow-[0_12px_40px_rgb(0_0_0/0.6)]">
          {toast.tone === "error" ? <CircleAlert className="size-5 shrink-0 text-signal-solid" aria-hidden /> : <Check className="size-5 shrink-0" aria-hidden />}
          <p className="text-[0.9375rem] font-medium">{toast.text}</p>
          {toast.href && (
            <Link href={toast.href} onClick={dismissToast} className="inline-flex min-h-11 shrink-0 items-center px-2 text-[0.9375rem] font-semibold underline underline-offset-4 focus-visible:outline-ink">
              {toast.action}
            </Link>
          )}
          <button type="button" onClick={dismissToast} aria-label={t.nav.close} className="grid size-11 shrink-0 place-items-center rounded-md hover:bg-black/5 focus-visible:outline-ink">
            <X className="size-4" aria-hidden />
          </button>
        </div>
      )}
    </div>
  );
}
