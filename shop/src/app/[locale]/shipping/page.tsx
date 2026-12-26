import type { Metadata } from "next";
import { contentMeta, ContentPage } from "@/components/site/content-page";
import { ShippingCalculator } from "@/components/site/shipping-calculator";
import { Money } from "@/components/ui/price";
import { getDictionary } from "@/i18n";
import { fill, type Locale, pick, plural } from "@/i18n/config";
import { getCatalog } from "@/lib/catalog/queries";
import { formatNumber } from "@/lib/format";
import { regionOptions } from "@/lib/regions";
import { getSettings, getZones } from "@/lib/settings";

export const generateMetadata = async ({ params }: PageProps<"/[locale]/shipping">): Promise<Metadata> => contentMeta((await params).locale as Locale, "shipping");

export default async function ShippingPage({ params }: PageProps<"/[locale]/shipping">) {
  const locale = (await params).locale as Locale;
  const t = getDictionary(locale);
  const c = t.shippingCalc;
  const [zones, { categories, products }, { commerce }] = await Promise.all([getZones(), getCatalog(), getSettings()]);
  const groups = categories.map((category) => ({
    label: pick(category.name, locale),
    items: products.filter((p) => p.category.slug === category.slug).map((p) => ({ slug: p.slug, name: pick(p.name, locale), weight: p.shippingWeight, price: p.price })),
  })).filter((g) => g.items.length);
  const money = (value: number) => <Money value={value} rate={commerce.eur_rate} locale={locale} />;
  const cell = "border-b border-line py-3.5 pr-6 text-left align-top last:pr-0";
  const sameWeight = new Set(zones.map((z) => z.includedKg)).size === 1;
  return (
    <ContentPage locale={locale} slug="shipping">
      {groups.length > 0 && zones.length > 0 && <ShippingCalculator zones={zones} regions={regionOptions(locale)} groups={groups} />}
      {zones.length > 0 && (
        <section aria-labelledby="zones" className="mb-14">
          <h2 id="zones" className="mb-4 text-[2.25rem]">{c.zones}</h2>
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-labelledby="zones">
            <table className="w-full min-w-[40rem] border-collapse">
              <thead className="text-sm text-fog">
                <tr>{[c.zone, sameWeight ? fill(c.base, { kg: formatNumber(zones[0].includedKg, locale) }) : t.cart.shipping, c.extra, c.eta, c.cod].map((label) => <th key={label} scope="col" className={`${cell} font-normal`}>{label}</th>)}</tr>
              </thead>
              <tbody>
                {zones.map((z) => (
                  <tr key={z.id}>
                    <th scope="row" className={`${cell} font-medium`}>{pick(z.name, locale)}</th>
                    <td className={cell}>{money(z.basePrice)}{!sameWeight && <span className="block text-sm text-fog">{fill(c.base, { kg: formatNumber(z.includedKg, locale) })}</span>}</td>
                    <td className={cell}>{money(z.pricePerExtraKg)}</td>
                    <td className={cell}>{z.etaMin === z.etaMax ? "" : `${z.etaMin}–`}{plural(c.days, z.etaMax, locale)}</td>
                    <td className={cell}>{z.codAllowed && commerce.cod_enabled ? t.specs.yes : t.specs.no}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </ContentPage>
  );
}
