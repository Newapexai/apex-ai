import type { Metadata } from "next";
import Link from "next/link";
import { AdminHead, Panel, Table } from "@/components/admin/layout";
import { DemoTag, PayTag } from "@/components/admin/tags";
import { en, requireStaff } from "@/lib/admin";
import { formatDateTime, formatMdl } from "@/lib/format";
import { maibReady } from "@/lib/payments/maib";
import { getSettings } from "@/lib/settings";

export const metadata: Metadata = { title: "Payments" };

export default async function PaymentsPage() {
  const { db } = await requireStaff();
  const [{ data: open, error }, { data: payments }, { commerce }] = await Promise.all([
    db.from("orders").select("id, number, full_name, total, payment_method, payment_status, status, created_at").in("payment_status", ["unpaid", "pending", "failed"]).not("status", "in", "(cancelled,returned)").eq("is_demo", false).order("created_at").limit(100),
    db.from("payments").select("id, amount, method, status, note, provider_ref, created_at, orders (id, number, full_name, is_demo)").order("created_at", { ascending: false }).limit(100),
    getSettings(),
  ]);
  if (error) throw new Error(error.message);
  const money = (n: number) => formatMdl(Number(n), "en");
  const due = open.reduce((sum, o) => sum + Number(o.total), 0);
  return (
    <>
      <AdminHead title="Payments" text="Cash, pickup and bank transfers are recorded on the order. Card payments arrive from maib by themselves." />
      <div className="mb-8 grid gap-5 lg:grid-cols-2">
        <Panel title="Waiting for money"><p className="text-[1.65rem] font-semibold">{money(due)}</p><p className="text-sm text-fog">{open.length} open {open.length === 1 ? "order" : "orders"}, sample orders left out</p></Panel>
        <Panel title="Card payments"><p>{!commerce.maib_enabled ? "Switched off in Settings." : maibReady ? "maib is connected." : "Switched on, but the maib keys are missing on the server, so customers do not see this method."}</p></Panel>
      </div>
      <h2 className="mb-4 text-3xl">Not paid yet</h2>
      <Table label="Orders not paid yet" head={["Order", "Customer", "Method", "State", { label: "Total", right: true }]} empty="Every order is paid.">
        {open.map((o) => <tr key={o.id}><td><Link className="font-medium underline-offset-4 hover:underline" href={`/admin/orders/${o.id}`}>{o.number}</Link><span className="block text-sm text-fog">{formatDateTime(o.created_at, "en")}</span></td><td>{o.full_name}</td><td>{en.checkout.methods[o.payment_method]}</td><td><PayTag status={o.payment_status} /></td><td className="text-right tabular-nums">{money(o.total)}</td></tr>)}
      </Table>
      <h2 className="mt-12 mb-4 text-3xl">All payments</h2>
      <Table label="All payments" head={["Date", "Order", "Method", "State", { label: "Amount", right: true }]} empty="No payments yet.">
        {(payments ?? []).map((p) => <tr key={p.id}><td className="whitespace-nowrap">{formatDateTime(p.created_at, "en")}</td><td><Link className="font-medium underline-offset-4 hover:underline" href={`/admin/orders/${p.orders.id}`}>{p.orders.number}</Link> {p.orders.is_demo && <DemoTag />}<span className="block text-sm text-fog">{p.orders.full_name}</span></td><td>{en.checkout.methods[p.method]}{(p.note || p.provider_ref) && <span className="block max-w-64 truncate text-sm text-fog">{p.note || p.provider_ref}</span>}</td><td><PayTag status={p.status} /></td><td className="text-right tabular-nums">{p.status === "refunded" && "−"}{money(p.amount)}</td></tr>)}
      </Table>
    </>
  );
}
