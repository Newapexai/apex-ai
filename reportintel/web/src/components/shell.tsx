"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { type ReactNode, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { LiveProvider, useApi, useLive } from "@/lib/live";
import { day, usd } from "@/lib/format";
import type { Me } from "@/lib/types";
import { Session, useMe } from "./session";
import { Button, Card, Coin, Notice } from "./ui";

const GROUPS: [string, [string, string][]][] = [
  ["Market", [["/", "Overview"], ["/scanner", "Market Scanner"], ["/trending", "Trending Tokens"], ["/opportunities", "AI Opportunities"], ["/watchlist", "Watchlists"], ["/predictions", "Prediction History"]]],
  ["Trading", [["/autotrade", "Auto Trading"], ["/positions", "Trading Positions"], ["/history", "Trade History"], ["/portfolio", "Portfolio"], ["/wallet", "Wallets"], ["/backtest", "Backtest"]]],
  ["Account", [["/subscription", "Subscription"], ["/settings", "Account Settings"]]],
];

export function Mark() {
  return <span className="inline-flex items-center gap-2 font-semibold tracking-tight"><svg viewBox="0 0 32 32" className="size-6" aria-hidden><path d="M5 22.5 11.5 15l4.5 4L27 8" fill="none" stroke="#7fb2ff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" /><circle cx="27" cy="8" r="3" fill="#7fb2ff" /></svg>ReportIntel</span>;
}

function Nav({ close }: { close?: () => void }) {
  const path = usePathname(), { me } = useMe();
  return (
    <nav aria-label="Main" className="space-y-5 text-[13.5px]">
      {[...GROUPS, ...(me.admin ? [["Operator", [["/admin", "Administration"]]] as (typeof GROUPS)[number]] : [])].map(([group, links]) => (
        <div key={group}><div className="mb-1 px-3 text-[12px] text-faint">{group}</div>
          <ul>{links.map(([href, label]) => {
            const on = href === "/" ? path === "/" : path.startsWith(href);
            return <li key={href}><Link href={href} onClick={close} aria-current={on ? "page" : undefined} className={`block rounded-md px-3 py-1.5 ${on ? "bg-raised font-medium text-text" : "text-dim hover:text-text"}`}>{label}</Link></li>;
          })}</ul></div>
      ))}
    </nav>
  );
}

type Hit = { mint: string; symbol: string; name: string; liquidity: number | null; verified: boolean | null };
function Search() {
  const router = useRouter(), [q, setQ] = useState(""), [hits, setHits] = useState<Hit[] | null>(null), [note, setNote] = useState("");
  const go = (mint: string) => { setQ(""); setHits(null); router.push(`/token/${mint}`); };
  useEffect(() => {
    const t = q.trim();
    if (t.length < 2 || t.length >= 32) return setHits(null);
    let stale = false;
    const timer = setTimeout(async () => { try { const h = await api<Hit[]>(`/search?q=${encodeURIComponent(t)}`); if (!stale) { setHits(h); setNote(h.length ? "" : "No token found."); } } catch (e) { if (!stale) { setHits([]); setNote(e instanceof Error ? e.message : ""); } } }, 350);
    return () => { stale = true; clearTimeout(timer); };
  }, [q]);
  return (
    <form role="search" className="relative w-full max-w-md" onSubmit={(e) => { e.preventDefault(); const t = q.trim(); if (/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(t)) go(t); else if (hits?.[0]) go(hits[0].mint); }}>
      <input className="field" type="search" aria-label="Find a token" placeholder="Token address, symbol or name" value={q} onChange={(e) => setQ(e.target.value)} />
      {hits && <div className="absolute z-30 mt-1 w-full overflow-hidden rounded-md border border-line bg-raised shadow-xl">{note && <div className="px-3 py-2 text-dim">{note}</div>}
        {hits.map((h) => <button key={h.mint} type="button" onClick={() => go(h.mint)} className="flex w-full items-center justify-between gap-3 px-3 py-2 text-left hover:bg-line/50"><Coin symbol={h.symbol} name={h.name} mint={h.mint} /><span className="text-right text-[12.5px] text-dim">{h.verified ? "verified" : "unverified"}<br />{usd(h.liquidity)} liquidity</span></button>)}</div>}
    </form>
  );
}

function Status() {
  const { connected } = useLive();
  return <span className="flex items-center gap-2 text-[13px] whitespace-nowrap text-dim"><span aria-hidden className={`size-2 rounded-full ${connected ? "bg-up" : "bg-warn"}`} />{connected ? "Live" : "Reconnecting"}</span>;
}

function RiskNotice() {
  const { reload } = useMe(), [read, setRead] = useState(false);
  return (
    <main className="mx-auto max-w-2xl p-5 py-12"><Mark />
      <Card className="mt-6" title="Please read this first">
        <ul className="list-disc space-y-2 pl-5 text-dim">
          <li>Meme coins are extremely risky. You can lose everything you put in.</li>
          <li>Scores and probabilities are estimates. They are often wrong, and nobody can promise a profit.</li>
          <li>Every trade costs network fees, pool fees and price impact. A stop-loss can sell far below its limit when a price collapses.</li>
          <li>Automatic trading uses a separate trading wallet. Its key is held by ReportIntel&apos;s signing service, within limits that you sign. Put in only what you can lose.</li>
          <li>We never ask for your recovery phrase. Anyone who does is a thief.</li>
          <li>This is not financial advice.</li>
        </ul>
        <label className="my-4 flex items-start gap-3"><input type="checkbox" className="mt-1 size-4 accent-[#2f6fd0]" checked={read} onChange={(e) => setRead(e.target.checked)} /><span>I have read this and accept the risk.</span></label>
        <Button tone="primary" disabled={!read} run={async () => { await api("/risk", "POST"); reload(); }}>Continue</Button>
      </Card></main>
  );
}

function Frame({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false), { me } = useMe(), s = me.subscription;
  return (
    <div className="mx-auto flex max-w-[88rem]">
      <aside className="sticky top-0 hidden h-dvh w-56 shrink-0 overflow-y-auto border-r border-line px-3 py-5 lg:block"><div className="mb-6 px-3"><Mark /></div><Nav /></aside>
      <div className="min-w-0 flex-1">
        <div className="sticky top-0 z-20 flex items-center gap-3 border-b border-line bg-ink/95 px-4 py-2.5 backdrop-blur sm:px-7">
          <button className="rounded-md border border-line px-3 py-1.5 lg:hidden" aria-expanded={open} onClick={() => setOpen(!open)}>Menu</button>
          <Search /><div className="ml-auto hidden sm:block"><Status /></div>
        </div>
        {open && <div className="border-b border-line bg-surface p-4 lg:hidden"><Nav close={() => setOpen(false)} /></div>}
        <main className="px-4 py-6 sm:px-7">
          {s.status !== "active" && <div className="mb-5"><Notice tone="warn">{s.status === "suspended" ? "Your account is suspended. Please contact support." : s.status === "none" ? "You have no subscription yet." : s.status === "revoked" ? "Your subscription was revoked." : `Your subscription ended on ${day(s.expires_at)}.`} Positions, sales and withdrawals always stay available. <Link className="text-accent underline" href="/subscription">Go to subscription</Link></Notice></div>}
          {s.status === "active" && s.days_left < 3 && <div className="mb-5"><Notice tone="warn">Your subscription ends on {day(s.expires_at)}. <Link className="text-accent underline" href="/subscription">Renew</Link></Notice></div>}
          {children}
        </main>
        <footer className="px-4 py-8 text-[12.5px] text-faint sm:px-7">Estimates, not financial advice. You can lose everything you invest. <Link href="/legal" className="underline">Risks, fees and permissions</Link></footer>
      </div>
    </div>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const q = useApi<Me>("/me", [], 120);
  if (!q.data) return <main className="grid min-h-dvh place-items-center p-6">{q.error ? <Notice tone="warn">{q.error} <button className="underline" onClick={() => q.reload()}>Try again</button></Notice> : <span className="text-dim">Loading…</span>}</main>;
  return <Session value={{ me: q.data, reload: q.reload }}>{q.data.risk_accepted ? <LiveProvider><Frame>{children}</Frame></LiveProvider> : <RiskNotice />}</Session>;
}
