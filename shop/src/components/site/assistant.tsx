"use client";

import { MessageCircle } from "lucide-react";
import dynamic from "next/dynamic";
import { usePathname } from "next/navigation";
import { Suspense, useSyncExternalStore } from "react";
import { useI18n } from "@/i18n/client";

const Panel = dynamic(() => import("./assistant-panel"), { ssr: false });

/** Opened from the floating button and from links on product pages, which can bring a first question along. */
let state = { open: false, used: false, question: "" };
const listeners = new Set<() => void>();
const update = (next: Partial<typeof state>) => {
  state = { ...state, ...next };
  listeners.forEach((listener) => listener());
};
export const openAssistant = (question = "") => update({ open: true, used: true, question });
export const closeAssistant = () => update({ open: false, question: "" });
const closed = state;
const useAssistant = () => useSyncExternalStore((l) => (listeners.add(l), () => listeners.delete(l)), () => state, () => closed);

function Launcher() {
  const { t } = useI18n();
  const { open, used, question } = useAssistant();
  const [, , page] = usePathname().split("/");
  // Nothing should distract or cover the form while paying.
  if (page === "checkout") return null;
  return (
    <>
      {!open && (
        <button type="button" onClick={() => openAssistant()} aria-label={t.assistant.open} title={t.assistant.open}
          className="fixed right-4 bottom-4 z-30 grid size-14 place-items-center rounded-full bg-white text-ink shadow-[0_10px_30px_rgb(0_0_0/0.55)] transition-transform duration-200 hover:scale-105 focus-visible:outline-offset-4 sm:right-6 sm:bottom-6">
          <MessageCircle className="size-6" aria-hidden />
        </button>
      )}
      {used && <Panel open={open} question={question} />}
    </>
  );
}
export const Assistant = () => <Suspense><Launcher /></Suspense>;

export function AskButton({ question, className = "link text-left" }: { question?: string; className?: string }) {
  const { t } = useI18n();
  return <button type="button" className={className} onClick={() => openAssistant(question)}>{t.product.askAssistant}</button>;
}
