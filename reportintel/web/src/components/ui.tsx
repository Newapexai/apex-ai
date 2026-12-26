"use client";

import Link from "next/link";
import { type ButtonHTMLAttributes, cloneElement, type ReactElement, type ReactNode, useEffect, useId, useRef, useState } from "react";
import { message } from "@/lib/api";
import { NONE, pct, scan, short } from "@/lib/format";

const TONES = {
  primary: "bg-accent-deep text-white hover:bg-[#3a7ce0]", plain: "border border-line bg-raised hover:border-faint", danger: "bg-[#a63a3a] text-white hover:bg-[#b94545]", quiet: "text-dim hover:text-text",
};

/** Runs the action, blocks a second press meanwhile and shows what went wrong right below. */
export function Button({ tone = "plain", run, children, className = "", disabled, small, ...rest }: Omit<ButtonHTMLAttributes<HTMLButtonElement>, "onClick"> & { tone?: keyof typeof TONES; run?: () => unknown; small?: boolean }) {
  const [busy, setBusy] = useState(false), [error, setError] = useState("");
  return (
    <span className={`inline-flex max-w-full flex-col gap-1 ${className.includes("w-full") ? "w-full" : ""}`}>
      <button type="button" {...rest} disabled={disabled || busy} aria-busy={busy}
        onClick={run && (async () => { setBusy(true); setError(""); try { await run(); } catch (e) { setError(message(e)); } finally { setBusy(false); } })}
        className={`inline-flex items-center justify-center gap-2 rounded-md font-medium transition-colors disabled:opacity-45 ${small ? "px-2.5 py-1 text-[13px]" : "min-h-9 px-3.5 py-1.5"} ${TONES[tone]} ${className}`}>
        {busy ? "Please wait…" : children}
      </button>
      {error && <span role="alert" className="max-w-sm text-[13px] text-down">{error}</span>}
    </span>
  );
}

export function Card({ title, aside, children, className = "" }: { title?: ReactNode; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`min-w-0 rounded-lg border border-line bg-surface p-4 sm:p-5 ${className}`}>
      {(title || aside) && <div className="mb-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-2">{title && <h2>{title}</h2>}{aside && <div className="text-[13px] text-dim">{aside}</div>}</div>}
      {children}
    </section>
  );
}

export function Page({ title, lead, aside, children }: { title: ReactNode; lead?: ReactNode; aside?: ReactNode; children: ReactNode }) {
  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div className="min-w-0"><h1>{title}</h1>{lead && <p className="mt-1 max-w-[68ch] text-dim">{lead}</p>}</div>
        {aside}
      </header>
      {children}
    </div>
  );
}

export function Stat({ label, value, note }: { label: string; value: ReactNode; note?: ReactNode }) {
  return <div className="min-w-0"><div className="text-[13px] text-dim">{label}</div><div className="num mt-0.5 truncate text-xl font-semibold">{value}</div>{note && <div className="text-[13px] text-faint">{note}</div>}</div>;
}
export const Stats = ({ children }: { children: ReactNode }) => <div className="grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-x-6 gap-y-4">{children}</div>;

export function Notice({ tone = "info", children }: { tone?: "info" | "warn" | "danger" | "good"; children: ReactNode }) {
  const c = { info: "border-line text-dim", warn: "border-warn/45 text-text", danger: "border-down/50 text-text", good: "border-up/45 text-text" }[tone];
  const sign = { info: "ℹ", warn: "⚠", danger: "⛔", good: "✓" }[tone];
  return <div role={tone === "danger" ? "alert" : undefined} className={`flex gap-3 rounded-md border bg-raised px-3.5 py-2.5 ${c}`}><span aria-hidden>{sign}</span><div className="min-w-0 flex-1">{children}</div></div>;
}

/** Loading, error and empty states of a query, so that a missing answer is never shown as an empty list. */
export function Load<T>({ q, empty, children }: { q: { data?: T; error?: string; reload: () => void }; empty?: ReactNode; children: (d: T) => ReactNode }) {
  if (q.data === undefined) {
    if (q.error) return <Notice tone="warn">{q.error} <button className="underline" onClick={() => q.reload()}>Try again</button></Notice>;
    return <div className="py-8 text-center text-faint" aria-busy="true">Loading…</div>;
  }
  const nothing = Array.isArray(q.data) && q.data.length === 0;
  return <>{q.error && <div className="mb-3"><Notice tone="warn">These figures may be old. {q.error}</Notice></div>}{nothing && empty ? <div className="py-8 text-center text-dim">{empty}</div> : children(q.data)}</>;
}

export function Change({ x, digits }: { x: number | null | undefined; digits?: number }) {
  if (x == null) return <span className="text-faint">{NONE}</span>;
  return <span className={`num whitespace-nowrap ${x > 0 ? "text-up" : x < 0 ? "text-down" : "text-dim"}`}>{x > 0 ? "▲ " : x < 0 ? "▼ " : ""}{pct(x, digits)}</span>;
}

export function Score({ x }: { x: number | null }) {
  if (x == null) return <span className="text-faint" title="Not analysed yet">{NONE}</span>;
  return <span className="inline-flex items-center gap-2"><span className="num w-7 text-right font-semibold">{x.toFixed(0)}</span><span aria-hidden className="h-1 w-12 overflow-hidden rounded-full bg-line"><span className="block h-full rounded-full bg-accent" style={{ width: `${x}%` }} /></span></span>;
}

export function Risk({ risk, level }: { risk: number | null; level: string | null }) {
  if (risk == null) return <span className="text-faint">not checked</span>;
  const c = risk >= 60 ? "text-down" : risk >= 30 ? "text-warn" : "text-text";
  return <span className={`num whitespace-nowrap ${c}`}>{risk} · {level}</span>;
}

/** Token pictures are not loaded: their servers belong to the token's creator, who would learn the visitor's address. */
export function Coin({ symbol, mint, name, big }: { symbol: string; mint: string; name?: string | null; big?: boolean }) {
  const hue = [...mint].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 360, 7);
  return (
    <span className="inline-flex min-w-0 items-center gap-2.5">
      <span aria-hidden className={`grid shrink-0 place-items-center rounded-full font-semibold text-white ${big ? "size-11 text-base" : "size-7 text-[11px]"}`} style={{ background: `oklch(0.42 0.07 ${hue})` }}>{[...symbol.replace(/^\$/, "")].slice(0, 2).join("").toUpperCase()}</span>
      <span className="min-w-0"><span className="block truncate font-medium">{symbol}</span>{name && <span className="block max-w-44 truncate text-[12px] text-faint">{name}</span>}</span>
    </span>
  );
}
export const CoinLink = (p: { symbol: string; mint: string; name?: string | null }) => <Link href={`/token/${p.mint}`} className="hover:text-accent"><Coin {...p} /></Link>;

export function Address({ value, kind = "account", full }: { value: string; kind?: "tx" | "token" | "account"; full?: boolean }) {
  const [done, setDone] = useState(false);
  return (
    <span className="inline-flex max-w-full items-center gap-2 font-mono text-[13px]">
      <a href={scan(kind, value)} target="_blank" rel="noopener noreferrer" className={`hover:text-accent hover:underline ${full ? "break-all" : ""}`}>{full ? value : short(value)}</a>
      <button aria-label="Copy" className="font-sans text-faint hover:text-text" onClick={async () => { await navigator.clipboard.writeText(value); setDone(true); setTimeout(() => setDone(false), 1500); }}>{done ? "copied" : "copy"}</button>
    </span>
  );
}

export function Table({ head, children, min = 640 }: { head: ReactNode[]; children: ReactNode; min?: number }) {
  return (
    <div className="-mx-4 overflow-x-auto px-4 sm:-mx-5 sm:px-5">
      <table className="w-full border-collapse text-left" style={{ minWidth: min }}>
        <thead><tr className="text-[12.5px] text-faint">{head.map((h, i) => <th key={i} scope="col" className={`border-b border-line py-2 pr-4 font-medium last:pr-0 ${i ? "text-right" : ""}`}>{h}</th>)}</tr></thead>
        <tbody className="[&>tr+tr]:border-t [&>tr+tr]:border-line/60 [&_td:last-child]:pr-0 [&_td:not(:first-child)]:text-right [&_td]:py-2.5 [&_td]:pr-4">{children}</tbody>
      </table>
    </div>
  );
}

export function Tabs<T extends string>({ value, set, options }: { value: T; set: (v: T) => void; options: [T, string][] }) {
  return <div role="tablist" className="inline-flex max-w-full overflow-x-auto rounded-md border border-line bg-surface p-0.5">{options.map(([id, label]) => <button key={id} role="tab" aria-selected={value === id} onClick={() => set(id)} className={`rounded px-3 py-1 whitespace-nowrap ${value === id ? "bg-raised font-medium" : "text-dim hover:text-text"}`}>{label}</button>)}</div>;
}

/** `children` is the input itself, or a function that gets the ids when the input lies deeper. */
export function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: ReactElement<InputIds> | ((ids: InputIds) => ReactNode) }) {
  const id = useId(), ids = { id, "aria-describedby": hint ? `${id}-hint` : undefined };
  return <div className="min-w-0"><label htmlFor={id} className="mb-1 block text-[13px] text-dim">{label}</label>{typeof children === "function" ? children(ids) : cloneElement(children, ids)}{hint && <div id={`${id}-hint`} className="mt-1 text-[12.5px] text-faint">{hint}</div>}</div>;
}
type InputIds = { id?: string; "aria-describedby"?: string };

/** A number field that keeps what is being typed. `null` stands for "off" where that is allowed. */
export function NumberField({ label, value, set, unit, hint, optional }: { label: string; value: number | null; set: (v: number | null) => void; unit?: string; hint?: ReactNode; optional?: boolean }) {
  const [text, setText] = useState(value == null ? "" : String(value));
  const seen = useRef(value);
  useEffect(() => { if (value !== seen.current) { seen.current = value; setText(value == null ? "" : String(value)); } }, [value]);
  return (
    <Field label={label} hint={hint}>
      {(ids) => <span className="relative block">
        <input {...ids} className="field num" inputMode="decimal" value={text} placeholder={optional ? "off" : ""}
          onChange={(e) => { const t = e.target.value; setText(t); const n = Number(t.replace(",", ".")); const v = t.trim() === "" ? (optional ? null : seen.current) : n; if (v === null || Number.isFinite(v)) { seen.current = v; set(v); } }} />
        {unit && <span className="pointer-events-none absolute top-1/2 right-3 -translate-y-1/2 text-[13px] text-faint">{unit}</span>}
      </span>}
    </Field>
  );
}

export function Toggle({ on, set, label, disabled }: { on: boolean; set: (v: boolean) => void; label: ReactNode; disabled?: boolean }) {
  return (
    <button type="button" role="switch" aria-checked={on} disabled={disabled} onClick={() => set(!on)} className="flex w-full items-center justify-between gap-4 py-1.5 text-left disabled:opacity-50">
      <span>{label}</span><span aria-hidden className={`h-5 w-9 shrink-0 rounded-full p-0.5 transition-colors ${on ? "bg-accent-deep" : "bg-line"}`}><span className={`block size-4 rounded-full bg-white transition-transform ${on ? "translate-x-4" : ""}`} /></span>
    </button>
  );
}

export function Dialog({ title, close, children }: { title: string; close: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { const d = ref.current; if (d && !d.open) d.showModal(); }, []);
  return (
    <dialog ref={ref} onClose={close} aria-label={title} className="m-auto w-[min(34rem,calc(100vw-2rem))] rounded-xl border border-line bg-surface p-5 text-text backdrop:bg-black/70">
      <div className="mb-4 flex items-start justify-between gap-4"><h2 className="text-lg">{title}</h2><button aria-label="Close" className="text-dim hover:text-text" onClick={() => ref.current?.close()}>✕</button></div>
      {children}
    </dialog>
  );
}
