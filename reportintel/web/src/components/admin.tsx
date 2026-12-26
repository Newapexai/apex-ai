"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { ago, day, money, NONE, when } from "@/lib/format";
import { useApi } from "@/lib/live";
import type { Subscription } from "@/lib/types";
import { Button, Card, Dialog, Field, Load, Notice, NumberField, Stat, Stats, Table, Toggle } from "./ui";

interface Overview {
  customers: number; active_subscriptions: number; expired_subscriptions: number; active_keys: number; unused_keys: number; mrr: { currency: string; cents: number }[]; by_plan: { plan: string; count: number }[];
  trades: number; trades_24h: number; failed_24h: number; open_orders: number; open_positions: number; messages_waiting: number; errors_24h: number; ledger: Record<string, number>; halt: boolean; uptime_s: number | null;
  providers: { name: string; paused: boolean; ok?: number; failed?: number; last_error?: string | null; last_ok?: number | string | null }[]; jobs: Record<string, number>; scan: Record<string, string>; services: Record<string, boolean>; payments_configured: boolean;
}
const Dot = ({ ok, yes, no }: { ok: boolean; yes: string; no: string }) => <span className={ok ? "text-up" : "text-down"}><span aria-hidden>{ok ? "✓ " : "⛔ "}</span>{ok ? yes : no}</span>;
const uptime = (s: number | null) => (s == null ? NONE : s < 7200 ? `${Math.floor(s / 60)} min` : s < 172_800 ? `${Math.floor(s / 3600)} h` : `${Math.floor(s / 86_400)} days`);

export function System() {
  const q = useApi<Overview>("/admin/overview", ["scan"], 20), [sure, setSure] = useState(false), [note, setNote] = useState("");
  const halt = async (on: boolean) => { const r = await api<{ signer: boolean }>("/admin/halt", "POST", { on }); setNote(r.signer ? "" : "The platform follows, but the signing service could not be reached. Check it now."); setSure(false); await q.reload(); };
  return (
    <Load q={q}>{(d) => <>
      {d.halt && <Notice tone="danger">All trading is stopped for every customer. Withdrawals keep working.</Notice>}{note && <Notice tone="danger">{note}</Notice>}
      {!d.payments_configured && <Notice tone="warn">Online payment is not set up. Customers can only use activation keys.</Notice>}
      <Card title="Business"><Stats><Stat label="Customers" value={d.customers} /><Stat label="Active subscriptions" value={d.active_subscriptions} note={d.by_plan.map((p) => `${p.plan} ${p.count}`).join(", ")} /><Stat label="Monthly revenue" value={d.mrr.map((m) => money(m.cents, m.currency)).join(" + ") || "0"} note="paid subscriptions, per 30 days" /><Stat label="Expired subscriptions" value={d.expired_subscriptions} /><Stat label="Active keys" value={d.active_keys} note={`${d.unused_keys} unused`} /></Stats></Card>
      <Card title="Trading" aside={d.halt ? <Button small run={() => halt(false)}>Allow trading again</Button> : sure ? <span className="flex items-center gap-2">For all customers? <Button small tone="danger" run={() => halt(true)}>Yes, stop trading</Button><Button small run={() => setSure(false)}>Cancel</Button></span> : <Button small tone="danger" run={() => setSure(true)}>Stop all trading</Button>}>
        <Stats><Stat label="Confirmed transactions" value={d.trades} note={`${d.trades_24h} in 24 h`} /><Stat label="Failed or expired, 24 h" value={d.failed_24h} /><Stat label="In progress" value={d.open_orders} /><Stat label="Open positions" value={d.open_positions} /></Stats></Card>
      <div className="grid items-start gap-5 xl:grid-cols-2">
        <Card title="Services" aside={`Running for ${uptime(d.uptime_s)}`}><dl className="grid grid-cols-[1fr_auto] gap-y-1.5">{Object.entries(d.services).map(([k, v]) => <div key={k} className="contents"><dt className="capitalize">{k}</dt><dd><Dot ok={v} yes="running" no="no sign of life" /></dd></div>)}<dt>Errors in 24 h</dt><dd className="num text-right">{d.errors_24h}</dd><dt>Messages waiting</dt><dd className="num text-right">{d.messages_waiting}</dd><dt>Predictions stored</dt><dd className="num text-right">{d.ledger.predictions ?? NONE}</dd></dl>
          <h3 className="mt-4 mb-1 text-[13px] text-dim">Last run of each job</h3><dl className="grid grid-cols-[1fr_auto] gap-y-1">{Object.entries(d.jobs).map(([k, v]) => <div key={k} className="contents"><dt>{k}</dt><dd className="text-right text-dim">{ago(new Date(v * 1000).toISOString())}</dd></div>)}</dl></Card>
        <Card title="Data providers">{d.providers.length ? <Table min={340} head={["Provider", "State", "Last error"]}>{d.providers.map((p) => <tr key={p.name}><td>{p.name}</td><td><Dot ok={!p.paused} yes="available" no="paused after errors" /></td><td className="max-w-56 text-[12.5px] text-dim">{p.last_error ?? NONE}</td></tr>)}</Table> : <p className="text-dim">No requests have been made yet.</p>}</Card></div>
      <Flagged /></>}</Load>
  );
}

function Flagged() {
  const q = useApi<string[]>("/admin/flagged"), [text, setText] = useState(""), [note, setNote] = useState("");
  useEffect(() => { if (q.data) setText(q.data.join("\n")); }, [q.data]);
  return <Card title="Known malicious wallets"><Field label="One address per line. Tokens in which these wallets are large holders get a critical warning."><textarea className="field font-mono text-[13px]" rows={4} value={text} onChange={(e) => setText(e.target.value)} /></Field><div className="mt-3 flex items-center gap-3"><Button run={async () => { const r = await api<{ count: number }>("/admin/flagged", "PUT", { addresses: text.split(/\s+/).filter(Boolean) }); setNote(`${r.count} addresses saved.`); }}>Save list</Button><span role="status" className="text-dim">{note}</span></div></Card>;
}

const Pager = ({ page, set, full }: { page: number; set: (p: number) => void; full: boolean }) => (page || full ? <div className="mt-4 flex items-center gap-3"><Button small disabled={!page} run={() => set(page - 1)}>Newer</Button><span className="text-dim">Page {page + 1}</span><Button small disabled={!full} run={() => set(page + 1)}>Older</Button></div> : null);

export function Customers() {
  const [find, setFind] = useState(""), [page, setPage] = useState(0), [ask, setAsk] = useState("");
  const q = useApi<{ id: string; telegram_id: number; username: string | null; name: string | null; suspended: boolean; created_at: string; subscription: Subscription }[]>(`/admin/customers?page=${page}&q=${encodeURIComponent(find)}`);
  return (
    <Card title="Customers" aside={<input className="field max-w-64" type="search" aria-label="Find customers" placeholder="Name or Telegram ID" value={find} onChange={(e) => { setFind(e.target.value); setPage(0); }} />}>
      <Load q={q} empty="No customer found.">{(rows) => <><Table min={760} head={["Customer", "Telegram ID", "Plan", "Status", "Valid until", "Since", ""]}>{rows.map((c) => <tr key={c.id}><td><span className="font-medium">{c.name ?? c.username ?? "–"}</span>{c.username && <span className="text-dim"> @{c.username}</span>}</td><td className="num">{c.telegram_id}</td><td>{c.subscription.plan ?? "–"}</td><td>{c.suspended ? <span className="text-down">suspended</span> : c.subscription.status}</td><td>{day(c.subscription.expires_at)}</td><td>{day(c.created_at)}</td>
        <td>{c.suspended ? <Button small run={async () => { await api(`/admin/customers/${c.id}/suspend`, "POST", { on: false }); await q.reload(); }}>Restore</Button> : <Button small tone={ask === c.id ? "danger" : "plain"} run={async () => { if (ask !== c.id) return setAsk(c.id); await api(`/admin/customers/${c.id}/suspend`, "POST", { on: true }); setAsk(""); await q.reload(); }}>{ask === c.id ? "Really suspend?" : "Suspend"}</Button>}</td></tr>)}</Table><Pager page={page} set={setPage} full={rows.length === 50} /></>}</Load>
    </Card>
  );
}

interface Key { id: string; hint: string; plan_code: string; duration_days: number; status: string; source: string; note: string | null; created_at: string; customer_id: string | null; activated_at: string | null; expires_at: string | null; revoke_reason: string | null }
export function Keys() {
  const [status, setStatus] = useState(""), [hint, setHint] = useState(""), [page, setPage] = useState(0), q = useApi<Key[]>(`/admin/keys?status=${status}&hint=${encodeURIComponent(hint)}&page=${page}`);
  const [plan, setPlan] = useState("PRO"), [days, setDays] = useState<number | null>(30), [n, setN] = useState<number | null>(1), [promo, setPromo] = useState(false), [note, setNote] = useState(""), [codes, setCodes] = useState<string[] | null>(null), [kill, setKill] = useState<Key | null>(null), [reason, setReason] = useState("");
  return (
    <>
      <Card title="Generate keys"><div className="grid grid-cols-2 items-end gap-3 md:grid-cols-5"><Field label="Plan"><select className="field" value={plan} onChange={(e) => setPlan(e.target.value)}>{["STARTER", "PRO", "ELITE"].map((p) => <option key={p}>{p}</option>)}</select></Field><NumberField label="Days" value={days} set={setDays} /><NumberField label="Number of keys" value={n} set={setN} /><div className="col-span-2"><Field label="Note"><input className="field" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Who gets it, or which order" /></Field></div></div>
        <div className="mt-3 max-w-xs"><Toggle on={promo} set={setPromo} label="Promotional, no revenue" /></div>
        <div className="mt-3"><Button tone="primary" run={async () => { setCodes((await api<{ codes: string[] }>("/admin/keys", "POST", { plan, days, count: n, note: note || null, promo })).codes); await q.reload(); }}>Generate</Button></div></Card>
      <Card title="Keys" aside={<span className="flex gap-2"><input className="field w-40" aria-label="Last five characters" placeholder="Last 5 characters" value={hint} onChange={(e) => { setHint(e.target.value); setPage(0); }} /><select className="field w-36" aria-label="Status" value={status} onChange={(e) => { setStatus(e.target.value); setPage(0); }}><option value="">All</option>{["unused", "active", "replaced", "expired", "revoked"].map((s) => <option key={s}>{s}</option>)}</select></span>}>
        <Load q={q} empty="No keys.">{(rows) => <><Table min={820} head={["Ends with", "Plan", "Days", "Status", "Source", "Note", "Created", "Expires", ""]}>{rows.map((k) => <tr key={k.id}><td className="font-mono">{k.hint}</td><td>{k.plan_code}</td><td className="num">{k.duration_days}</td><td>{k.status}{k.revoke_reason && <div className="text-[12.5px] text-faint">{k.revoke_reason}</div>}</td><td>{k.source}</td><td className="max-w-40 truncate">{k.note ?? "–"}</td><td>{day(k.created_at)}</td><td>{day(k.expires_at)}</td><td>{k.status !== "revoked" && <Button small run={() => { setKill(k); setReason(""); }}>Revoke</Button>}</td></tr>)}</Table><Pager page={page} set={setPage} full={rows.length === 100} /></>}</Load></Card>
      {codes && <Dialog title={codes.length === 1 ? "New key" : `${codes.length} new keys`} close={() => setCodes(null)}><Notice tone="warn">Copy them now. Only a hash is stored, so nobody can show them again.</Notice><pre className="my-4 max-h-72 overflow-auto rounded-md border border-line bg-ink p-3 font-mono text-[13px]">{codes.join("\n")}</pre><Button run={() => navigator.clipboard.writeText(codes.join("\n"))}>Copy</Button></Dialog>}
      {kill && <Dialog title={`Revoke the key ending in ${kill.hint}?`} close={() => setKill(null)}><p className="mb-3 text-dim">The time that this key paid for ends at once. Other keys of the customer are not affected.</p><Field label="Reason"><input className="field" value={reason} onChange={(e) => setReason(e.target.value)} /></Field><div className="mt-4"><Button tone="danger" disabled={reason.trim().length < 3} run={async () => { await api(`/admin/keys/${kill.id}/revoke`, "POST", { reason }); setKill(null); await q.reload(); }}>Revoke key</Button></div></Dialog>}
    </>
  );
}

export function Promos() {
  const q = useApi<{ code: string; percent_off: number; plan_code: string | null; max_uses: number; uses: number; expires_at: string | null; active: boolean }[]>("/admin/promos");
  const [code, setCode] = useState(""), [percent, setPercent] = useState<number | null>(20), [uses, setUses] = useState<number | null>(100), [plan, setPlan] = useState(""), [until, setUntil] = useState("");
  return <>
    <Card title="New promotional code"><div className="grid grid-cols-2 gap-3 md:grid-cols-5"><Field label="Code"><input className="field uppercase" value={code} onChange={(e) => setCode(e.target.value)} /></Field><NumberField label="Discount" unit="%" value={percent} set={setPercent} /><NumberField label="Uses" value={uses} set={setUses} /><Field label="Plan"><select className="field" value={plan} onChange={(e) => setPlan(e.target.value)}><option value="">All</option>{["STARTER", "PRO", "ELITE"].map((p) => <option key={p}>{p}</option>)}</select></Field><Field label="Valid until"><input className="field" type="date" value={until} onChange={(e) => setUntil(e.target.value)} /></Field></div>
      <div className="mt-3"><Button tone="primary" disabled={code.length < 3} run={async () => { await api("/admin/promos", "POST", { code, percent_off: percent, max_uses: uses, plan_code: plan || null, expires_at: until ? `${until}T23:59:59Z` : null }); setCode(""); await q.reload(); }}>Create code</Button></div></Card>
    <Card title="Promotional codes"><Load q={q} empty="No codes yet.">{(rows) => <Table min={560} head={["Code", "Discount", "Plan", "Used", "Valid until", "Status", ""]}>{rows.map((p) => <tr key={p.code}><td className="font-mono">{p.code}</td><td className="num">{p.percent_off}%</td><td>{p.plan_code ?? "all"}</td><td className="num">{p.uses} of {p.max_uses}</td><td>{day(p.expires_at)}</td><td>{p.active ? "active" : "ended"}</td><td>{p.active && <Button small run={async () => { await api(`/admin/promos/${p.code}`, "DELETE"); await q.reload(); }}>End</Button>}</td></tr>)}</Table>}</Load></Card></>;
}

interface PlanRow { code: string; name: string; price_cents: number; currency: string; period_days: number; features: string[]; limits: Record<string, number>; active: boolean; rank: number }
function PlanForm({ p, features, saved }: { p: PlanRow; features: Record<string, string>; saved: () => Promise<void> }) {
  const [x, setX] = useState(p), [note, setNote] = useState(""), put = (c: Partial<PlanRow>) => { setX({ ...x, ...c }); setNote(""); };
  return <Card title={p.code} aside={<span role="status">{note}</span>}><div className="space-y-4">
    <div className="grid grid-cols-2 gap-3"><Field label="Name"><input className="field" value={x.name} onChange={(e) => put({ name: e.target.value })} /></Field><NumberField label="Price" unit={x.currency.toUpperCase()} value={x.price_cents / 100} set={(v) => put({ price_cents: Math.round((v ?? 0) * 100) })} /><NumberField label="Period" unit="days" value={x.period_days} set={(v) => put({ period_days: v ?? 30 })} />{Object.entries(x.limits).map(([k, v]) => <NumberField key={k} label={k.replaceAll("_", " ")} value={v} set={(n) => put({ limits: { ...x.limits, [k]: n ?? 0 } })} />)}</div>
    <div>{Object.entries(features).map(([id, label]) => <Toggle key={id} label={label} on={x.features.includes(id)} set={(on) => put({ features: on ? [...x.features, id] : x.features.filter((f) => f !== id) })} />)}</div>
    <Toggle label="On sale" on={x.active} set={(active) => put({ active })} />
    <Button tone="primary" run={async () => { const { name, price_cents, period_days, features: f, limits, active } = x; await api(`/admin/plans/${p.code}`, "PUT", { name, price_cents, period_days, features: f, limits, active }); setNote("Saved"); await saved(); }}>Save {p.code}</Button></div></Card>;
}
export function Plans() {
  const q = useApi<{ features: Record<string, string>; plans: PlanRow[] }>("/admin/plans");
  return <><p className="text-dim">Prices apply to new purchases. Features and limits apply at once, also to running subscriptions.</p><Load q={q}>{(d) => <div className="grid items-start gap-5 xl:grid-cols-3">{d.plans.map((p) => <PlanForm key={p.code} p={p} features={d.features} saved={q.reload} />)}</div>}</Load></>;
}

export function Payments() {
  const [page, setPage] = useState(0), q = useApi<{ id: string; customer_id: string; provider: string; plan_code: string; amount_cents: number; currency: string; promo_code: string | null; status: string; created_at: string; verified_at: string | null }[]>(`/admin/payments?page=${page}`);
  return <Card title="Payments" aside="A payment counts only after the server has checked it with Stripe."><Load q={q} empty="No payments yet.">{(rows) => <><Table min={720} head={["Payment", "Customer", "Plan", "Amount", "Code", "Status", "Started", "Verified"]}>{rows.map((p) => <tr key={p.id}><td className="font-mono text-[13px]" title={p.id}>{p.id.slice(0, 8)}</td><td className="font-mono text-[13px]" title={p.customer_id}>{p.customer_id.slice(0, 8)}</td><td>{p.plan_code}</td><td className="num">{money(p.amount_cents, p.currency)}</td><td>{p.promo_code ?? "–"}</td><td>{p.status}</td><td>{when(p.created_at)}</td><td>{when(p.verified_at)}</td></tr>)}</Table><Pager page={page} set={setPage} full={rows.length === 100} /></>}</Load></Card>;
}

export function Logs() {
  const q = useApi<{ errors: { ts: string; component: string; message: string }[]; audit: { ts: string; actor: string; action: string; customer_id: string | null; detail: unknown }[]; models: { name: string; active: boolean; created_at: string; metrics: Record<string, unknown> }[] }>("/admin/logs", [], 30);
  return <Load q={q}>{(d) => <>
    <Card title="Errors">{d.errors.length ? <Table min={560} head={["Time", "Part", "Message"]}>{d.errors.map((e, i) => <tr key={i}><td className="whitespace-nowrap">{when(e.ts)}</td><td>{e.component}</td><td className="text-[13px] break-words">{e.message}</td></tr>)}</Table> : <p className="text-dim">No errors were recorded.</p>}</Card>
    <Card title="Audit log" aside="Cannot be changed or deleted"><Table min={680} head={["Time", "Who", "Action", "Customer", "Detail"]}>{d.audit.map((a, i) => <tr key={i}><td className="whitespace-nowrap">{when(a.ts)}</td><td>{a.actor}</td><td>{a.action}</td><td className="font-mono text-[12.5px]">{a.customer_id?.slice(0, 8) ?? "–"}</td><td className="max-w-80 font-mono text-[12px] break-words text-dim">{JSON.stringify(a.detail)}</td></tr>)}</Table></Card>
    <Card title="AI models">{d.models.length ? <Table min={480} head={["Model", "In use", "Trained", "Measurements"]}>{d.models.map((m) => <tr key={m.name}><td>{m.name}</td><td>{m.active ? "yes" : "no"}</td><td>{when(m.created_at)}</td><td className="font-mono text-[12px] break-words text-dim">{JSON.stringify(m.metrics)}</td></tr>)}</Table> : <p className="text-dim">No model has been trained yet. Until 600 predictions are measured, the fixed formula is used.</p>}</Card></>}</Load>;
}
