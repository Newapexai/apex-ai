"use client";

import { ArrowUp, RotateCcw, X } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import type { AssistantProduct } from "@/app/api/assistant/route";
import { Money } from "@/components/ui/price";
import { Rich } from "@/components/ui/rich";
import { useI18n } from "@/i18n/client";
import type { AssistantState } from "@/lib/assistant/engine";
import { closeAssistant } from "./assistant";

type Message =
  | { from: "you"; text: string }
  | { from: "shop"; text: string[]; products: AssistantProduct[]; links: { href: string; label: string }[]; suggestions: string[] };

const start: AssistantState = { need: {}, shown: [] };

export default function AssistantPanel({ open, question }: { open: boolean; question: string }) {
  const { t, locale, eurRate, demoMode } = useI18n();
  const a = t.assistant;
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const memory = useRef<AssistantState>(start);
  const field = useRef<HTMLInputElement>(null);
  const end = useRef<HTMLDivElement>(null);
  const asked = useRef("");

  async function send(raw: string) {
    const message = raw.trim().slice(0, 400);
    if (!message || busy) return;
    setMessages((list) => [...list, { from: "you", text: message }]);
    setInput("");
    setError("");
    setBusy(true);
    try {
      const response = await fetch("/api/assistant", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ locale, message, state: memory.current, currency: document.documentElement.dataset.currency === "EUR" ? "EUR" : "MDL" }),
      });
      if (response.status === 429) setError(a.limited);
      else if (!response.ok) setError(a.error);
      else {
        const { state, ...reply } = await response.json();
        memory.current = state;
        setMessages((list) => [...list, { from: "shop", ...reply }]);
      }
    } catch {
      setError(a.error);
    } finally {
      setBusy(false);
      field.current?.focus({ preventScroll: true });
    }
  }

  useEffect(() => {
    if (open) field.current?.focus();
  }, [open]);
  useEffect(() => {
    // A question that came with the button is sent once.
    if (open && question && asked.current !== question) {
      asked.current = question;
      // eslint-disable-next-line react-hooks/set-state-in-effect -- starts a request, as if the visitor had typed it
      void send(question);
    }
  });
  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [messages, busy, error]);

  const last = messages.at(-1);
  const suggestions = messages.length === 0 ? a.examples : last?.from === "shop" ? last.suggestions : [];

  return (
    <section
      aria-label={a.title}
      hidden={!open}
      onKeyDown={(event) => event.key === "Escape" && closeAssistant()}
      className="animate-rise fixed inset-x-0 bottom-0 z-50 flex h-[min(42rem,88dvh)] flex-col border-t border-line-strong bg-coal shadow-[0_-10px_60px_rgb(0_0_0/0.7)] sm:inset-x-auto sm:right-6 sm:bottom-6 sm:w-[26rem] sm:rounded-lg sm:border hidden:hidden"
    >
      <header className="flex items-center gap-1 border-b border-line py-2 pr-2 pl-4">
        <h2 className="mr-auto text-2xl">{a.title}</h2>
        {messages.length > 0 && (
          <button type="button" aria-label={a.reset} title={a.reset} className="grid size-11 place-items-center rounded-md hover:bg-white/8"
            onClick={() => { memory.current = start; setMessages([]); setError(""); field.current?.focus(); }}>
            <RotateCcw className="size-4" aria-hidden />
          </button>
        )}
        <button type="button" aria-label={t.nav.close} onClick={closeAssistant} className="grid size-11 place-items-center rounded-md hover:bg-white/8"><X className="size-5" aria-hidden /></button>
      </header>
      <div className="flex-1 space-y-5 overflow-y-auto p-4" role="log" aria-live="polite" tabIndex={0}>
        <p className="text-[0.9375rem] text-mist">{a.intro}</p>
        {messages.map((message, i) =>
          message.from === "you" ? (
            <p key={i} className="ml-auto w-fit max-w-[85%] rounded-lg rounded-br-sm bg-white px-3.5 py-2 text-[0.9375rem] text-ink"><span className="sr-only">{a.you}: </span>{message.text}</p>
          ) : (
            <div key={i} className="space-y-3 text-[0.9375rem]">
              {message.text.map((line, n) => <p key={n}>{line}</p>)}
              {message.products.length > 0 && (
                <ul className="space-y-2">
                  {message.products.map((product) => (
                    <li key={product.slug}>
                      <Link href={`/${locale}/product/${product.slug}`} className="flex items-center gap-3 rounded-md border border-line p-2 transition-colors hover:border-line-strong hover:bg-white/5">
                        <span className="studio relative size-16 shrink-0 overflow-hidden rounded-md">
                          {product.image && <Image src={product.image} alt="" fill sizes="64px" className="object-contain p-1 mix-blend-multiply" />}
                        </span>
                        <span>
                          <span className="block font-medium">{product.name}</span>
                          <span className="num text-lg">{product.from ? <Rich text={t.product.from} price={<Money value={product.price} rate={eurRate} locale={locale} />} /> : <Money value={product.price} rate={eurRate} locale={locale} />}</span>
                          {!product.inStock && <span className="ml-2 text-sm text-fog">{t.product.outOfStock}</span>}
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
              {message.links.length > 0 && <p className="flex flex-wrap gap-x-4 gap-y-1">{message.links.map((link) => <Link key={link.href} href={`/${locale}${link.href}`} className="link inline-flex min-h-6 items-center">{link.label}</Link>)}</p>}
            </div>
          ),
        )}
        {busy && <p className="animate-fade text-[0.9375rem] text-fog">{a.thinking}…</p>}
        {error && <p role="alert" className="text-[0.9375rem] text-signal">{error}</p>}
        {!busy && suggestions.length > 0 && (
          <ul className="flex flex-wrap gap-2">
            {suggestions.map((text) => (
              <li key={text}><button type="button" onClick={() => send(text)} className="min-h-10 rounded-full border border-line-strong px-3.5 py-1.5 text-left text-sm transition-colors hover:border-white hover:bg-white/5">{text}</button></li>
            ))}
          </ul>
        )}
        <div ref={end} />
      </div>
      <form className="border-t border-line p-3" onSubmit={(event) => { event.preventDefault(); void send(input); }}>
        <div className="flex gap-2">
          <label htmlFor="assistant-input" className="sr-only">{a.title}</label>
          <input id="assistant-input" ref={field} value={input} onChange={(event) => setInput(event.target.value)} maxLength={400} autoComplete="off" placeholder={a.placeholder} className="field min-w-0 flex-1" />
          <button type="submit" disabled={busy || !input.trim()} aria-label={a.send} className="btn btn-primary px-3"><ArrowUp className="size-5" aria-hidden /></button>
        </div>
        <p className="mt-2 text-xs text-fog">{a.disclaimer}{demoMode && ` ${t.demo.banner}`}</p>
      </form>
    </section>
  );
}
