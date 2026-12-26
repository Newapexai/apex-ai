"use client";

import { ArrowRight, Trash2 } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Money } from "@/components/ui/price";
import { Empty } from "@/components/ui/page-head";
import { useI18n } from "@/i18n/client";
import { fill, pick } from "@/i18n/config";
import { cartSuggestions } from "@/lib/actions/suggestions";
import { cart, useCart, useDiscountCode, useMounted, useRegion } from "@/lib/client/store";
import { useQuote } from "@/lib/client/use-quote";
import { DiscountCode } from "./discount-code";
import { LinePhoto } from "./line-photo";
import { Quantity } from "./quantity";
import { Totals } from "./totals";

export function CartView({ regions }: { regions: { value: string; label: string }[] }) {
  const { t, locale, eurRate } = useI18n();
  const c = t.cart;
  const mounted = useMounted();
  const items = useCart();
  const code = useDiscountCode();
  const region = useRegion();
  const [delivery, setDelivery] = useState<"courier" | "pickup" | null>(null);
  const method = delivery ?? (region ? "courier" : null);
  const { quote, status, retry } = useQuote({ items, delivery: method, region, code });

  const ids = [...new Set(quote?.lines.flatMap((l) => l.product_id ?? []) ?? [])].sort().join(",");
  const [suggestions, setSuggestions] = useState<React.ReactNode>(null);
  useEffect(() => {
    if (!ids) return;
    let current = true;
    cartSuggestions(ids.split(","), locale).then((cards) => current && setSuggestions(cards), () => {});
    return () => { current = false; };
  }, [ids, locale]);

  if (!mounted) return <div aria-hidden className="h-96 border-t border-line" />;
  if (!items.length) return <Empty title={c.empty} text={c.emptyText}><Link href={`/${locale}/shop`} className="btn btn-primary">{c.browse}</Link></Empty>;
  if (!quote) {
    return status === "failed"
      ? <Empty title={t.common.error} text={c.failed}><button type="button" onClick={retry} className="btn btn-primary">{c.retry}</button></Empty>
      : <p role="status" className="border-t border-line py-14 text-mist">{c.loading}…</p>;
  }

  const busy = status === "loading";
  const lines = items.flatMap((item) => { const line = quote.lines.find((l) => l.variant_id === item.variantId); return line ? [{ ...line, quantity: item.quantity }] : []; });
  return (
    <>
      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_24rem] lg:gap-16">
        <ul className="border-t border-line">
          {lines.map((line) => {
            const name = pick(line.name, locale) || "–";
            const title = pick(line.variant_title, locale);
            return (
              <li key={line.variant_id} className="flex gap-4 border-b border-line py-5 sm:gap-6">
                <LinePhoto src={line.image_url} className="size-24 sm:size-28" />
                <div className="flex min-w-0 flex-1 flex-col gap-3">
                  <div className="flex flex-wrap justify-between gap-x-6 gap-y-1">
                    <div className="min-w-0">
                      <h2 className="text-[1.6rem]">{line.slug ? <Link href={`/${locale}/product/${line.slug}`} className="underline-offset-4 hover:underline">{name}</Link> : name}</h2>
                      {title && <p className="mt-1 text-sm text-mist">{title}</p>}
                      {line.is_demo && <p className="mt-1 text-sm text-fog">{t.demo.badge}</p>}
                    </div>
                    {line.unit_price !== null && <p className="num text-2xl"><Money value={Number(line.unit_price) * line.quantity} rate={eurRate} locale={locale} /></p>}
                  </div>
                  {line.issue && <p role="alert" className="text-sm text-signal">{fill(c.issues[line.issue], { n: line.stock })}</p>}
                  <div className="mt-auto flex items-center justify-between gap-4">
                    <Quantity name={name} value={line.quantity} max={Math.max(line.stock, 1)} onChange={(n) => cart.setQuantity(line.variant_id, n)} />
                    <button type="button" onClick={() => cart.remove(line.variant_id)} aria-label={fill(c.removeItem, { name })} className="inline-flex min-h-11 items-center gap-2 rounded-md px-2 text-sm text-mist hover:text-white">
                      <Trash2 className="size-4" aria-hidden /><span className="max-sm:sr-only">{c.remove}</span>
                    </button>
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
        <section aria-label={c.total} className="space-y-6 rounded-lg border border-line bg-coal p-5 sm:p-6 lg:sticky lg:top-28">
          <DiscountCode quote={quote} />
          <fieldset>
            <legend className="label">{c.estimate}</legend>
            <select aria-label={c.region} className="field" value={method === "pickup" ? "pickup" : region}
              onChange={(event) => { const v = event.target.value; if (v === "pickup") setDelivery("pickup"); else { setDelivery(v ? "courier" : null); cart.setRegion(v); } }}>
              <option value="">{c.chooseRegion}</option>
              <option value="pickup">{c.pickup}</option>
              {regions.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
            </select>
            {quote.shipping?.error === "no_zone" && <p role="alert" className="mt-2 text-sm text-warn">{c.noZone} <Link href={`/${locale}/contact`} className="link">{t.contact.title}</Link></p>}
          </fieldset>
          <Totals quote={quote} busy={busy} />
          {status === "failed" && <p role="alert" className="text-sm text-signal">{c.failed} <button type="button" className="link" onClick={retry}>{c.retry}</button></p>}
          <Link href={`/${locale}/checkout`} aria-disabled={quote.has_issue || undefined} tabIndex={quote.has_issue ? -1 : undefined} className="btn btn-primary min-h-13 w-full text-base">{c.checkout}<ArrowRight className="size-5" aria-hidden /></Link>
          {quote.has_demo && <p className="text-sm text-fog">{t.demo.order}</p>}
        </section>
      </div>
      {suggestions && <section className="pt-20"><h2 className="mb-7 text-[clamp(2.25rem,4.5vw,3.5rem)]">{c.goesWith}</h2>{suggestions}</section>}
    </>
  );
}
