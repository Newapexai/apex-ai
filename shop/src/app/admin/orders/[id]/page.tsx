import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { z } from "zod";
import { Check, Num, Select, Area, Text } from "@/components/admin/fields";
import { ActionButton, AdminForm } from "@/components/admin/form";
import { AdminHead, Panel } from "@/components/admin/layout";
import { DemoTag, OrderTag, PayTag } from "@/components/admin/tags";
import { LinePhoto } from "@/components/cart/line-photo";
import { localeNames, type Locale } from "@/i18n/config";
import { askBank, recordPayment, setOrderStatus } from "@/lib/actions/admin/orders";
import { en, name, requireStaff } from "@/lib/admin";
import { emailReady } from "@/lib/email";
import { formatDateTime, formatEur, formatMdl } from "@/lib/format";
import { regionName } from "@/lib/regions";
import { Constants, type Enums } from "@/lib/supabase/database.types";

export const metadata: Metadata = { title: "Order" };

const next: Partial<Record<Enums<"order_status">, Enums<"order_status">>> = { pending: "confirmed", confirmed: "processing", ready_for_pickup: "delivered", shipped: "delivered" };

export default async function OrderPage({ params }: PageProps<"/admin/orders/[id]">) {
  const { db } = await requireStaff();
  const { id } = await params;
  if (!z.uuid().safeParse(id).success) notFound();
  const { data: o } = await db.from("orders").select("*, order_items (*), order_events (*), payments (*)").eq("id", id).maybeSingle();
  if (!o) notFound();
  const money = (n: number) => formatMdl(Number(n), "en");
  const closed = o.status === "cancelled" || o.status === "returned";
  const suggested = o.status === "processing" ? (o.delivery_method === "pickup" ? "ready_for_pickup" : "shipped") : (next[o.status] ?? o.status);
  const allowed = closed ? [o.status] : Constants.public.Enums.order_status.filter((s) => (s !== "returned" || o.status === "delivered") && (o.delivery_method === "pickup" ? s !== "shipped" : s !== "ready_for_pickup"));
  const row = "flex justify-between gap-6 py-2";
  return (
    <>
      <AdminHead title={o.number} back={{ href: "/admin/orders", label: "All orders" }} text={`${formatDateTime(o.created_at, "en")}. Customer's language: ${localeNames[o.locale as Locale]}. Saw prices in ${o.display_currency}.`}>
        <a href={`/${o.locale}/order/${o.access_token}`} target="_blank" className="btn btn-ghost">Customer&apos;s view</a>
      </AdminHead>
      <div className="mb-6 flex flex-wrap items-center gap-2"><OrderTag status={o.status} /><PayTag status={o.payment_status} />{o.is_demo && <DemoTag />}</div>
      {o.is_demo && <p className="mb-6 rounded-lg border border-line-strong px-5 py-3 text-mist">This order holds sample products. The customer was told that nothing will be delivered, and it is left out of the sales figures.</p>}
      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_26rem]">
        <div className="grid gap-5">
          <Panel title="Items">
            <ul className="divide-y divide-line">
              {o.order_items.map((i) => (
                <li key={i.id} className="flex items-center gap-4 py-3 first:pt-0"><LinePhoto src={i.image_url} className="size-14" /><div className="min-w-0 flex-1"><p className="font-medium">{name(i.name)}{i.variant_title && `, ${name(i.variant_title)}`}</p><p className="text-sm break-all text-fog">{i.sku}</p><p className="text-sm text-mist">{i.quantity} × {money(i.unit_price)}</p></div><p className="min-w-24 text-right tabular-nums">{money(i.line_total)}</p></li>
              ))}
            </ul>
            <dl className="mt-2 border-t border-line pt-3">
              <div className={row}><dt className="text-mist">Subtotal</dt><dd className="tabular-nums">{money(o.subtotal)}</dd></div>
              {Number(o.discount_total) > 0 && <div className={row}><dt className="text-mist">Discount {o.discount_code}</dt><dd className="tabular-nums">−{money(o.discount_total)}</dd></div>}
              <div className={row}><dt className="text-mist">Delivery</dt><dd className="tabular-nums">{money(o.shipping_total)}</dd></div>
              <div className={`${row} text-lg font-semibold`}><dt>Total</dt><dd className="tabular-nums">{money(o.total)}<span className="block text-right text-sm font-normal text-fog">{formatEur(Number(o.total), Number(o.eur_rate), "en")}</span></dd></div>
            </dl>
          </Panel>
          <Panel title="Payments" text={`Chosen at checkout: ${en.checkout.methods[o.payment_method]}.`}>
            {o.payments.length > 0 && (
              <ul className="mb-6 divide-y divide-line border-y border-line">
                {o.payments.map((p) => (
                  <li key={p.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 py-3"><PayTag status={p.status} /><span className="tabular-nums">{money(p.amount)}</span><span className="mr-auto text-sm text-fog">{en.checkout.methods[p.method]}, {formatDateTime(p.created_at, "en")}{p.note && `. ${p.note}`}{p.provider_ref && <span className="block break-all">maib {p.provider_ref}</span>}</span>
                    {p.provider_ref && p.status === "pending" && <ActionButton action={askBank.bind(null, p.provider_ref)}>Ask the bank</ActionButton>}
                  </li>
                ))}
              </ul>
            )}
            <AdminForm action={recordPayment.bind(null, o.id)} submit="Record" done="Recorded" className="grid gap-4 sm:grid-cols-2">
              <Select label="What happened" name="status" options={[{ value: "paid", label: "Money received" }, { value: "refunded", label: "Money returned" }]} defaultValue={o.payment_status === "paid" ? "refunded" : "paid"} />
              <Num label="Amount, MDL" name="amount" required defaultValue={o.total} />
              <Select label="Method" name="method" options={Constants.public.Enums.payment_method.map((m) => ({ value: m, label: en.checkout.methods[m] }))} defaultValue={o.payment_method} />
              <Text label="Note" name="note" maxLength={500} />
              <p className="text-sm text-fog sm:col-span-2">This only records the payment. A card refund is made in maib&apos;s own dashboard first, then recorded here.</p>
            </AdminForm>
          </Panel>
          <Panel title="History">
            <ol className="space-y-4">
              {[...o.order_events].sort((a, b) => b.id - a.id).map((e) => <li key={e.id} className="grid gap-x-6 sm:grid-cols-[11rem_1fr]"><span className="text-sm leading-6 text-fog">{formatDateTime(e.created_at, "en")}</span><p>{e.status && en.order.statuses[e.status]}{e.note && <span className="block text-mist">{e.note}</span>}{!e.is_public && <span className="block text-sm text-fog">Only staff see this</span>}</p></li>)}
            </ol>
          </Panel>
        </div>
        <div className="grid gap-5">
          <Panel title="Next step">
            <AdminForm key={o.status} action={setOrderStatus.bind(null, o.id)} submit="Update order" className="grid gap-4">
              <Select label="Status" name="status" options={allowed.map((s) => ({ value: s, label: en.order.statuses[s] }))} defaultValue={suggested} hint={closed ? "A cancelled or returned order cannot be reopened. Its items are back in stock." : "Cancelling or returning puts the items back in stock."} />
              <Text label="Tracking number" name="tracking" maxLength={100} defaultValue={o.tracking_number ?? ""} />
              <Area label="Note" name="note" maxLength={1000} rows={3} />
              <Check label="Customer sees the note" name="show" defaultChecked />
              <Check label="E-mail the customer" name="mail" defaultChecked={emailReady} disabled={!emailReady} hint={emailReady ? undefined : "Outgoing mail is not set up on the server."} />
            </AdminForm>
          </Panel>
          <Panel title="Customer">
            <address className="space-y-1 not-italic">
              <p className="font-medium">{o.full_name}</p>
              <p><a className="link" href={`tel:${o.phone.replace(/[^\d+]/g, "")}`}>{o.phone}</a></p>
              <p><a className="link break-all" href={`mailto:${o.email}?subject=${encodeURIComponent(`Order ${o.number}`)}`}>{o.email}</a></p>
              <p className="pt-3 text-mist">{o.delivery_method === "pickup" ? "Picks up in Chișinău" : <>{o.street}<br />{o.city}{o.postal_code && `, ${o.postal_code}`}<br />{regionName(o.region, "en")}</>}</p>
              {o.customer_note && <p className="mt-3 border-l-2 border-line-strong pl-3">{o.customer_note}</p>}
            </address>
          </Panel>
        </div>
      </div>
    </>
  );
}
