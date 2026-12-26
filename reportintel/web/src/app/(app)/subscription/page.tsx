"use client";

import { useEffect, useState } from "react";
import { useMe } from "@/components/session";
import { Button, Card, Field, Load, Notice, Page, Stat, Stats } from "@/components/ui";
import { api } from "@/lib/api";
import { day, money } from "@/lib/format";
import { useApi } from "@/lib/live";
import type { Plan } from "@/lib/types";

const LIMITS: Record<string, string> = { scan_rows: "tokens per list", watchlist: "watched tokens", alert_rules: "alert rules", max_positions: "open positions" };

export default function SubscriptionPage() {
  const { me, reload } = useMe(), s = me.subscription, q = useApi<{ plans: Plan[]; online_payment: boolean }>("/plans"), [code, setCode] = useState(""), [promo, setPromo] = useState(""), [note, setNote] = useState(""), [paid, setPaid] = useState(false);
  useEffect(() => {
    if (!new URLSearchParams(location.search).has("paid")) return;
    setPaid(true);
    const t = setInterval(reload, 4000), end = setTimeout(() => clearInterval(t), 60_000);
    return () => { clearInterval(t); clearTimeout(end); };
  }, [reload]);
  const label = { none: "No subscription", active: "Active", expired: "Expired", revoked: "Revoked", suspended: "Suspended" }[s.status];
  return (
    <Page title="Subscription" lead="You pay for a period. Nothing renews by itself, and ReportIntel takes no share of profits and no fee on trades.">
      {paid && <Notice>Thank you. Your plan becomes active as soon as Stripe has confirmed the payment to our server, normally within a few seconds.</Notice>}
      <Card><Stats><Stat label="Status" value={label} /><Stat label="Plan" value={s.name ?? "–"} /><Stat label={s.status === "active" ? "Valid until" : "Ended"} value={day(s.expires_at)} note={s.status === "active" ? `${s.days_left} days left` : undefined} /><Stat label="Renewals" value={s.renewals} /></Stats></Card>
      <Card title="Activate a key"><form className="flex flex-wrap items-start gap-3" onSubmit={(e) => e.preventDefault()}><div className="min-w-0 flex-1 basis-80"><Field label="Activation key" hint="A key for your current plan adds its days. A key for another plan converts the time you have left."><input className="field font-mono" autoComplete="off" spellCheck={false} placeholder="RI-PRO-XXXXX-XXXXX-XXXXX-XXXXX-XXXXX" value={code} onChange={(e) => setCode(e.target.value)} /></Field></div>
        <span className="sm:pt-6"><Button type="submit" tone="primary" disabled={code.trim().length < 20} run={async () => { await api("/activate", "POST", { code }); setCode(""); setNote("Your subscription is active."); reload(); }}>Activate</Button></span></form>{note && <div className="mt-3"><Notice tone="good">{note}</Notice></div>}</Card>
      <Load q={q}>{(d) => <>
        <div className="grid gap-4 md:grid-cols-3">{d.plans.map((p) => { const mine = s.status === "active" && s.plan === p.code; return (
          <section key={p.code} className={`flex flex-col rounded-lg border bg-surface p-5 ${mine ? "border-accent-deep" : "border-line"}`}>
            <h2 className="flex items-baseline justify-between text-lg">{p.name}{mine && <span className="text-[13px] font-normal text-accent">Your plan</span>}</h2>
            <p className="mt-1"><span className="num text-2xl font-semibold">{money(p.price_cents, p.currency)}</span> <span className="text-dim">for {p.period_days} days</span></p>
            <ul className="my-4 flex-1 space-y-1.5 text-dim">{Object.entries(p.limits).filter(([, v]) => v > 0).map(([k, v]) => <li key={k}><span className="num text-text">{v}</span> {LIMITS[k] ?? k}</li>)}{p.features.map((f) => <li key={f.id}>{f.label}</li>)}</ul>
            {d.online_payment && <Button tone={mine ? "primary" : "plain"} className="w-full" run={async () => location.assign((await api<{ url: string }>("/checkout", "POST", { plan: p.code, promo: promo.trim() || null })).url)}>{mine ? "Renew" : "Buy"} {p.name}</Button>}
          </section>); })}</div>
        {d.online_payment ? <Card><div className="max-w-xs"><Field label="Promotional code" hint="It is taken into account when you press Buy."><input className="field" value={promo} onChange={(e) => setPromo(e.target.value)} /></Field></div></Card> : <Notice>Online payment is not set up. You get an activation key from the operator.</Notice>}</>}</Load>
    </Page>
  );
}
