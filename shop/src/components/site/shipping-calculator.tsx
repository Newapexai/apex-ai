"use client";

import { useId, useState } from "react";
import { Money } from "@/components/ui/price";
import { Rich } from "@/components/ui/rich";
import { useI18n } from "@/i18n/client";
import { pick, plural } from "@/i18n/config";
import { cart, useRegion } from "@/lib/client/store";
import { shippingPrice, type Zone, zoneFor } from "@/lib/shipping";

type Props = { zones: Zone[]; regions: { value: string; label: string }[]; groups: { label: string; items: { slug: string; name: string; weight: number; price: number }[] }[] };

export function ShippingCalculator({ zones, regions, groups }: Props) {
  const { t, locale, eurRate } = useI18n();
  const c = t.shippingCalc;
  const region = useRegion();
  const id = useId();
  const products = groups.flatMap((g) => g.items);
  const [slug, setSlug] = useState(products[0]?.slug ?? "");
  const product = products.find((p) => p.slug === slug);
  const zone = region ? zoneFor(zones, region) : null;
  const price = zone && product ? shippingPrice(zone, product.weight, product.price) : null;
  return (
    <section aria-labelledby="calculator" className="mb-14 grid gap-6 rounded-lg border border-line bg-coal p-5 sm:p-8 md:grid-cols-2">
      <h2 id="calculator" className="text-[2.25rem] md:col-span-2">{c.title}</h2>
      <div>
        <label htmlFor={`${id}-region`} className="label">{c.region}</label>
        <select id={`${id}-region`} className="field" value={region} onChange={(event) => cart.setRegion(event.target.value)}><option value="">{t.cart.chooseRegion}</option>{regions.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}</select>
      </div>
      <div>
        <label htmlFor={`${id}-product`} className="label">{c.product}</label>
        <select id={`${id}-product`} className="field" value={slug} onChange={(event) => setSlug(event.target.value)}>{groups.map((g) => <optgroup key={g.label} label={g.label}>{g.items.map((p) => <option key={p.slug} value={p.slug}>{p.name}</option>)}</optgroup>)}</select>
      </div>
      <div role="status" className="min-h-16 border-t border-line pt-5 md:col-span-2">
        {region && !zone && <p className="text-warn">{t.cart.noZone}</p>}
        {zone && price !== null && (
          <div className="flex flex-wrap items-baseline justify-between gap-x-8 gap-y-2">
            <p className="text-mist">{c.result}: {pick(zone.name, locale)}, {plural(t.cart.eta, zone.etaMax, locale).replace("{min}", String(zone.etaMin))}</p>
            <p className="num text-4xl font-extrabold">{price === 0 ? t.cart.free : <Money value={price} rate={eurRate} locale={locale} />}</p>
            {price > 0 && zone.freeOver !== null && <p className="w-full text-sm text-fog"><Rich text={c.freeOver} min={<Money value={zone.freeOver} rate={eurRate} locale={locale} />} /></p>}
          </div>
        )}
        {!region && <p className="text-fog">{t.cart.chooseRegion}</p>}
      </div>
    </section>
  );
}
