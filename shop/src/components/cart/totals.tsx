"use client";

import { Money } from "@/components/ui/price";
import { Rich } from "@/components/ui/rich";
import { useI18n } from "@/i18n/client";
import { pick, plural } from "@/i18n/config";
import type { Quote } from "@/lib/cart-types";
import { formatMdl } from "@/lib/format";

export function Totals({ quote, busy }: { quote: Quote; busy: boolean }) {
  const { t, locale, eurRate } = useI18n();
  const c = t.cart;
  const money = (value: number) => <Money value={Number(value)} rate={eurRate} locale={locale} />;
  const ship = quote.shipping;
  const eta = ship && ship.price !== null && ship.eta_max_days ? plural(c.eta, ship.eta_max_days, locale).replace("{min}", String(ship.eta_min_days)) : "";
  return (
    <dl aria-busy={busy} className={`space-y-2.5 transition-opacity ${busy ? "opacity-50" : ""}`}>
      <div className="flex justify-between gap-4"><dt className="text-mist">{c.subtotal}</dt><dd>{money(quote.subtotal)}</dd></div>
      {Number(quote.discount_total) > 0 && <div className="flex justify-between gap-4"><dt className="text-mist">{c.discount}</dt><dd>−{money(quote.discount_total)}</dd></div>}
      <div className="flex justify-between gap-4">
        <dt className="text-mist">{c.shipping}{ship?.zone && <span className="block text-sm text-fog">{pick(ship.zone, locale)}{eta && `, ${eta}`}</span>}</dt>
        <dd className="text-right">{!ship ? <span className="text-sm text-fog">{c.shippingLater}</span> : ship.price === null ? "–" : Number(ship.price) === 0 ? c.free : money(ship.price)}</dd>
      </div>
      <div className="flex items-baseline justify-between gap-4 border-t border-line pt-4"><dt className="font-semibold">{c.total}</dt><dd className="num text-[2.1rem] font-extrabold">{money(quote.total)}</dd></div>
      <p className="cur-eur text-sm text-fog"><Rich text={t.checkout.chargedIn} total={<span className="whitespace-nowrap">{formatMdl(Number(quote.total), locale)}</span>} /></p>
    </dl>
  );
}
