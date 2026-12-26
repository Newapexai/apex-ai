import { CalendarDays, MapPin, Truck, Wrench } from "lucide-react";
import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { CategoryTiles } from "@/components/home/category-tiles";
import { CopyCode } from "@/components/home/copy-code";
import { Hero } from "@/components/home/hero";
import { RangeFinder } from "@/components/home/range-finder";
import { ProductRow } from "@/components/product/card";
import { AskButton } from "@/components/site/assistant";
import { Section } from "@/components/ui/section";
import { getDictionary } from "@/i18n";
import { fill, type Locale, pick } from "@/i18n/config";
import { getBestSellers, getCatalog } from "@/lib/catalog/queries";
import { isVehicle, realRange } from "@/lib/catalog/types";
import { absolute, jsonLd, pageMeta } from "@/lib/seo";
import { getSettings } from "@/lib/settings";

export async function generateMetadata({ params }: PageProps<"/[locale]">): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  const { store, home } = await getSettings();
  return { ...pageMeta(locale, "", { title: store.name, description: getDictionary(locale).meta.description }), title: { absolute: `${store.name}: ${pick(home.title, locale)}` } };
}

export default async function HomePage({ params }: PageProps<"/[locale]">) {
  const locale = (await params).locale as Locale;
  const t = getDictionary(locale);
  const h = t.home;
  const [catalog, bestIds, { store, commerce, home, promo }] = await Promise.all([getCatalog(), getBestSellers(), getSettings()]);
  const { products } = catalog;
  const context = { locale, rate: commerce.eur_rate };

  const featured = products.filter((p) => p.isFeatured).slice(0, 4);
  const best = bestIds.flatMap((id) => products.find((p) => p.id === id) ?? []).slice(0, 4);
  const picks = products.filter((p) => p.isStaffPick && !featured.includes(p)).slice(0, 4);
  const offers = products.filter((p) => p.compareAt).sort((a, b) => b.compareAt! / b.price - a.compareAt! / a.price).slice(0, 4);
  const ranged = products
    .filter((p) => isVehicle(p.kind) && p.specs.range && p.stock > 0)
    .sort((a, b) => a.price - b.price)
    .map((p) => ({ slug: p.slug, name: pick(p.name, locale), reach: realRange(p.specs.range!), price: p.price, image: p.media.find((m) => m.type === "image")?.url ?? null }));

  const night = products.find((p) => p.slug === "ootd-t30");

  const facts = [
    { icon: Truck, title: h.factDelivery, text: h.factDeliveryText, href: "/shipping" },
    { icon: MapPin, title: h.factPickup, text: h.factPickupText, href: "/contact" },
    { icon: CalendarDays, title: h.factReturn, text: h.factReturnText, href: "/returns" },
    { icon: Wrench, title: h.factParts, text: h.factPartsText, href: "/shop/spare-parts" },
  ];
  const organization = {
    "@context": "https://schema.org", "@type": "Store", name: store.name, url: absolute(`/${locale}`), image: absolute("/hero/og.jpg"),
    ...(store.phone && { telephone: store.phone }), ...(store.email && { email: store.email }),
    ...(store.address && { address: { "@type": "PostalAddress", streetAddress: store.address, addressCountry: "MD" } }),
  };

  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd(organization) }} />
      <Hero title={pick(home.title, locale)} subtitle={pick(home.subtitle, locale)} image={home.image_url} cta={h.cta} ctaHref={`/${locale}${home.cta_href}`} secondary={h.ctaRange} secondaryHref="#range" />

      <nav aria-label={h.brands} className="border-b border-line">
        <ul className="shell scrollbar-none flex items-center gap-x-10 overflow-x-auto py-5 lg:justify-between">
          {catalog.brands.map((brand) => (
            <li key={brand.id}><Link href={`/${locale}/shop?brand=${brand.slug}`} className="font-display inline-flex min-h-11 items-center text-3xl font-bold whitespace-nowrap text-fog transition-colors hover:text-white">{brand.name}</Link></li>
          ))}
        </ul>
      </nav>

      <Section title={h.categories} className="reveal"><CategoryTiles categories={catalog.categories} locale={locale} /></Section>

      {featured.length > 0 && <Section title={h.featured} link={{ href: `/${locale}/shop`, label: h.viewAll }}><ProductRow products={featured} {...context} /></Section>}

      {ranged.length > 0 && (
        <section id="range" aria-labelledby="range-title" className="mt-24 scroll-mt-20 border-y border-line bg-coal py-16 lg:mt-32 lg:py-24">
          <div className="shell"><RangeFinder vehicles={ranged} /></div>
        </section>
      )}

      {best.length >= 3 ? (
        <Section title={h.bestSellers}><ProductRow products={best} {...context} /></Section>
      ) : (
        picks.length > 0 && <Section title={h.staffPicks} note={h.staffPicksNote}><ProductRow products={picks} {...context} /></Section>
      )}

      {promo.is_active && (
        <section className="shell reveal pt-20 lg:pt-28" aria-labelledby="promo-title">
          <div className="grid items-center gap-8 rounded-lg bg-signal-solid p-7 text-white sm:p-10 lg:grid-cols-[1fr_auto] lg:px-14 lg:py-12">
            <div>
              <h2 id="promo-title" className="text-[clamp(2.5rem,5.5vw,4.5rem)]"><Link href={`/${locale}${promo.href}`} className="underline-offset-8 hover:underline">{pick(promo.title, locale)}</Link></h2>
              <p className="mt-3 max-w-prose text-lg">{pick(promo.text, locale)}</p>
            </div>
            {promo.code && <CopyCode code={promo.code} />}
          </div>
        </section>
      )}

      {offers.length > 0 && <Section title={h.offers} link={{ href: `/${locale}/shop?sale=1`, label: h.viewAll }}><ProductRow products={offers} {...context} /></Section>}

      <section className="relative isolate mt-24 overflow-hidden lg:mt-32" aria-labelledby="night-title">
        <Image src="/hero/night.webp" alt="" fill sizes="100vw" className="-z-20 object-cover object-[50%_60%]" />
        <div className="absolute inset-0 -z-10 bg-linear-to-t from-ink via-ink/70 to-ink/40 lg:bg-linear-to-r lg:from-ink lg:via-ink/75 lg:to-ink/10" />
        <div className="shell flex min-h-[34rem] flex-col justify-end py-14 lg:justify-center lg:py-24">
          <h2 id="night-title" className="max-w-[11ch] text-[clamp(3rem,7vw,6rem)]">{h.nightTitle}</h2>
          <p className="mt-5 max-w-md text-lg text-paper">{h.nightText}</p>
          <div className="mt-7 flex flex-wrap items-center gap-x-6 gap-y-3">
            <AskButton question="" className="btn btn-primary" />
            {night && <Link href={`/${locale}/product/${night.slug}`} className="link inline-flex min-h-11 items-center">{fill(h.nightPhoto, { name: pick(night.name, locale) })}</Link>}
          </div>
        </div>
      </section>

      <Section title={h.facts}>
        <ul className="grid gap-x-8 gap-y-10 sm:grid-cols-2 lg:grid-cols-4">
          {facts.map(({ icon: Icon, ...fact }) => (
            <li key={fact.title} className="border-t border-line-strong pt-5">
              <Icon className="size-6 text-mist" aria-hidden />
              <h3 className="mt-4 text-[1.65rem]"><Link href={`/${locale}${fact.href}`} className="underline-offset-4 hover:underline">{fact.title}</Link></h3>
              <p className="mt-2 text-[0.9375rem] text-mist">{fact.text}</p>
            </li>
          ))}
        </ul>
      </Section>
    </>
  );
}
