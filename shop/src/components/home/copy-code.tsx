"use client";

import { Check, Copy } from "lucide-react";
import { useState } from "react";
import { useI18n } from "@/i18n/client";

export function CopyCode({ code }: { code: string }) {
  const { t } = useI18n();
  const [copied, setCopied] = useState(false);
  return (
    <button type="button" className="btn min-h-14 border-2 border-dashed border-white/70 px-6 text-white hover:bg-white/10"
      onClick={async () => {
        await navigator.clipboard?.writeText(code).catch(() => {});
        setCopied(true);
        setTimeout(() => setCopied(false), 2500);
      }}>
      <span className="num text-3xl tracking-wide">{code}</span>
      {copied ? <Check className="size-5" aria-hidden /> : <Copy className="size-5" aria-hidden />}
      <span className="sr-only" aria-live="polite">{copied ? t.home.promoCopied : t.home.promoCopy}</span>
    </button>
  );
}
