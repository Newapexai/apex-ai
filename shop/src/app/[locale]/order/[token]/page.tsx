import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { OrderProgress } from "@/components/account/order-status";
import { LinePhoto } from "@/components/cart/line-photo";
import { Money } from "@/components/ui/price";
import { Submit } from "@/components/ui/submit";
import { getDictionary } from "@/i18n";
import { fill, type Locale, pick } from "@/i18n/config";
import { cancelOrder } from "@/lib/actions/account";
import { payOrder } from "@/lib/actions/checkout";
import { formatDate, formatDateTime, formatMdl } from "@/lib/format";
import { getOrderByToken } from "@/lib/orders";
import { maibReady } from "@/lib/payments/maib";
import { regionName } from "@/lib/regions";
import { getUser } from "@/lib/session";
import { getBankDetails, getSettings } from "@/lib/settings";

type Props = PageProps<"/[locale]/order/[token]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const t = getDictionary((await params).locale as Locale);
  // The address is a secret link: keep it out of search engines and out of the Referer header.
  return { title: t.account.orders, robots: { index: false, follow: false }, referrer: "no-referrer" };
}

export default async function OrderPage({ params, searchParams }: Props) {
  return (
    <div className="shell pt-8 lg:pt-12">
      <Suspense fallback={<div aria-hidden className="h-[40rem]" />}><OrderView params={params} searchParams={searchParams} /></Suspense>
    </div>
  );
}

async function OrderView({ params, searchParams }: Pick<Props, "params" | "searchParams">) {
  const [{ token, ...rest }, query] = await Promise.all([params, searchParams]);
  const locale = rest.locale as Locale;
  const t = getDictionary(locale);
  const o = t.order;
  const [order, user, { store, commerce }] = await Promise.all([getOrderByToken(token), getUser(), getSettings()]);
  if (!order) notFound();

  const rate = Number(order.eur_rate);
  const money = (value: number) => <Money value={Number(value)} rate={rate} locale={locale} />;
  const open = !["cancelled", "returned"].includes(order.status);
  const unpaid = !["paid", "refunded"].includes(order.payment_status);
  const bank = order.payment_method === "bank_transfer" && unpaid && open && !order.is_demo ? await getBankDetails() : null;
  const canPay = order.payment_method === "maib_card" && unpaid && open && !order.is_demo && maibReady && commerce.maib_enabled;
  const canCancel = user?.id === order.user_id && order.user_id !== null && order.status === "pending" && ["unpaid", "failed"].includes(order.payment_status);
  const isNew = query.new === "1";
  const row = "flex justify-between gap-6 py-2.5";

  return (
    <>
      <header>
        {isNew && <p className="num mb-3 text-3xl text-ok">{order.is_demo ? o.placedDemo : o.placed}</p>}
        <h1 className="text-[clamp(2.75rem,6vw,4.75rem)] font-extrabold">{fill(o.title, { number: order.number })}</h1>
        <div className="mt-4 max-w-prose space-y-2 text-lg text-mist">
          {order.is_demo ? <p>{t.demo.order}</p> : isNew && <p>{fill(o.placedText, { phone: order.phone })}</p>}
          {query.mail === "1" && <p>{fill(o.emailed, { email: order.email })}</p>}
          <p>{o.keep}</p>
        </div>
      </header>
      {query.pay === "failed" && unpaid && order.payment_method === "maib_card" && !order.is_demo && <p role="alert" className="mt-6 max-w-prose rounded-md border border-signal p-4">{t.checkout.errors.payment_start}</p>}

      <section aria-label={o.status} className="mt-10 border-y border-line py-7"><OrderProgress status={order.status} pickup={order.delivery_method === "pickup"} t={t} /></section>

      <div className="mt-10 grid items-start gap-12 lg:grid-cols-[minmax(0,1fr)_24rem] lg:gap-16">
        <div className="space-y-12">
          <section aria-labelledby="items">
            <h2 id="items" className="mb-3 text-3xl">{o.items}</h2>
            <ul>
              {order.order_items.map((item) => (
                <li key={item.id} className="flex items-center gap-4 border-b border-line py-4">
                  <LinePhoto src={item.image_url} className="size-18" />
                  <div className="min-w-0 flex-1">
                    <p className="font-medium">{pick(item.name, locale)}</p>
                    <p className="text-sm text-mist">{[pick(item.variant_title, locale), fill(o.quantity, { n: item.quantity })].filter(Boolean).join(", ")}</p>
                  </div>
                  <p>{money(item.line_total)}</p>
                </li>
              ))}
            </ul>
          </section>
          {bank && (
            <section aria-labelledby="bank" className="rounded-lg border border-line-strong p-5 sm:p-6">
              <h2 id="bank" className="text-3xl">{o.bank}</h2>
              <p className="mt-2 text-mist">{o.bankText}</p>
              <dl className="mt-4 divide-y divide-line">
                {[[o.beneficiary, bank.beneficiary], [o.iban, bank.iban], [o.bankName, bank.bank], ["BIC", bank.bic], [o.amount, formatMdl(Number(order.total), locale)], [t.track.number, order.number]].filter(([, v]) => v).map(([label, value]) => (
                  <div key={label} className={row}><dt className="text-mist">{label}</dt><dd className="text-right font-medium break-all select-all">{value}</dd></div>
                ))}
              </dl>
            </section>
          )}
          <section aria-labelledby="history">
            <h2 id="history" className="mb-3 text-3xl">{o.history}</h2>
            <ol className="space-y-3">
              {order.order_events.map((event) => (
                <li key={event.id} className="grid gap-x-6 sm:grid-cols-[12rem_1fr]">
                  <time dateTime={event.created_at} className="text-sm leading-6 text-fog">{formatDateTime(event.created_at, locale)}</time>
                  <p>{event.status && o.statuses[event.status]}{event.note && <span className="block text-mist">{event.note}</span>}</p>
                </li>
              ))}
            </ol>
          </section>
        </div>
        <aside className="rounded-lg border border-line bg-coal p-5 sm:p-6">
          <dl className="divide-y divide-line text-[0.9375rem]">
            <div className={row}><dt className="text-mist">{o.date}</dt><dd>{formatDate(order.created_at, locale)}</dd></div>
            <div className={row}><dt className="text-mist">{t.cart.subtotal}</dt><dd>{money(order.subtotal)}</dd></div>
            {Number(order.discount_total) > 0 && <div className={row}><dt className="text-mist">{t.cart.discount}{order.discount_code && ` (${order.discount_code})`}</dt><dd>−{money(order.discount_total)}</dd></div>}
            <div className={row}><dt className="text-mist">{t.cart.shipping}</dt><dd>{Number(order.shipping_total) === 0 ? t.cart.free : money(order.shipping_total)}</dd></div>
            <div className={`${row} items-baseline`}><dt className="font-semibold">{t.cart.total}</dt><dd className="num text-3xl font-extrabold">{money(order.total)}</dd></div>
            <div className={row}><dt className="text-mist">{o.payment}</dt><dd className="text-right">{t.checkout.methods[order.payment_method]}<span className={`block text-sm ${order.payment_status === "paid" ? "text-ok" : "text-fog"}`}>{o.paymentStatuses[order.payment_status]}</span></dd></div>
            <div className={row}>
              <dt className="text-mist">{order.delivery_method === "pickup" ? o.pickupAt : o.deliveryTo}</dt>
              <dd className="text-right">{order.delivery_method === "pickup" ? store.pickup_address || regionName("chisinau", locale) : <>{order.full_name}<span className="block text-sm text-mist">{[order.street, order.city, regionName(order.region, locale), order.postal_code].filter(Boolean).join(", ")}</span></>}</dd>
            </div>
            {order.tracking_number && <div className={row}><dt className="text-mist">{o.tracking}</dt><dd className="font-medium select-all">{order.tracking_number}</dd></div>}
          </dl>
          <div className="mt-5 space-y-3">
            {canPay && <form action={payOrder.bind(null, token, locale)}><Submit className="btn btn-primary w-full">{o.payNow}</Submit></form>}
            <Link href={`/${locale}/shop`} className="btn btn-ghost w-full">{o.reorder}</Link>
            {canCancel && <form action={cancelOrder.bind(null, order.id, token, locale)}><Submit className="btn btn-quiet w-full text-mist" confirm={fill(o.cancelConfirm, { number: order.number })}>{o.cancel}</Submit></form>}
          </div>
        </aside>
      </div>
    </>
  );
}
