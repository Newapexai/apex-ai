import { CalendarDays, Info, MapPin, ShieldCheck, Truck } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Badges, ProductRow } from "@/components/product/card";
import type { GalleryItem } from "@/components/product/gallery";
import { CompareButton, WishButton } from "@/components/product/list-buttons";
import { ProductTop } from "@/components/product/product-top";
import { Reviews } from "@/components/product/reviews";
import { SpecTable } from "@/components/product/spec-table";
import { AskButton } from "@/components/site/assistant";
import { Breadcrumbs } from "@/components/ui/breadcrumbs";
import { Markdown } from "@/components/ui/markdown";
import { Money } from "@/components/ui/price";
import { Rich } from "@/components/ui/rich";
import { Section } from "@/components/ui/section";
import { Stars } from "@/components/ui/stars";
import { getDictionary } from "@/i18n";
import { fill, type Locale, pick, plural } from "@/i18n/config";
import { getCatalog } from "@/lib/catalog/queries";
import { accessoriesFor, fitsWhat, similarTo } from "@/lib/catalog/related";
import { keySpecs, vehicleSpecs } from "@/lib/catalog/specs";
import { isVehicle, realRange, strongestPower } from "@/lib/catalog/types";
import { formatNumber } from "@/lib/format";
import { absolute, jsonLd, pageMeta } from "@/lib/seo";
import { getSettings, getZones } from "@/lib/settings";
import { shippingPrice, zoneFor } from "@/lib/shipping";

/** Known pages are prerendered. An unknown address waits for the server, so it can answer with a real 404. */
export const instant = false;

export async function generateStaticParams() {
  const { products } = await getCatalog();
  return products.length ? products.map((p) => ({ slug: p.slug })) : [{ slug: "none" }];
}

const find = async (slug: string) => (await getCatalog()).products.find((p) => p.slug === slug);

export async function generateMetadata({ params }: PageProps<"/[locale]/product/[slug]">): Promise<Metadata> {
  const { slug, ...rest } = await params;
  const locale = rest.locale as Locale;
  const product = await find(slug);
  if (!product) return {};
  return pageMeta(locale, `/product/${slug}`, {
    title: pick(product.name, locale), description: pick(product.summary, locale), image: product.media.find((m) => m.type === "image")?.url,
    // Sample products stay out of search engines.
    index: !product.isDemo,
  });
}

export default async function ProductPage({ params }: PageProps<"/[locale]/product/[slug]">) {
  const { slug, ...rest } = await params;
  const locale = rest.locale as Locale;
  const [catalog, zones, { commerce }] = await Promise.all([getCatalog(), getZones(), getSettings()]);
  const product = catalog.products.find((p) => p.slug === slug);
  if (!product) notFound();

  const t = getDictionary(locale);
  const p = t.product;
  const context = { locale, rate: commerce.eur_rate };
  const name = pick(product.name, locale);
  const vehicle = isVehicle(product.kind);
  const specs = keySpecs(product.specs, locale, t);
  const gallery: GalleryItem[] = product.media.map((m) => ({ type: m.type, url: m.url, poster: m.poster, alt: pick(m.alt, locale), fit: m.fit }));
  for (const v of product.variants) if (v.imageUrl && !gallery.some((g) => g.url === v.imageUrl)) gallery.push({ type: "image", url: v.imageUrl, poster: null, alt: pick(v.title, locale), fit: "contain" });

  const accessories = vehicle ? accessoriesFor(catalog, product).slice(0, 4) : [];
  const fits = vehicle ? null : fitsWhat(catalog, product);
  const similar = similarTo(catalog, product);
  const city = zoneFor(zones, "chisinau");
  const cityPrice = city && shippingPrice(city, product.shippingWeight, product.price);
  const rows = vehicle ? vehicleSpecs(product, locale, t) : [
    ...product.extraSpecs.map((e, i) => ({ key: `extra-${i}`, label: pick(e.label, locale), value: pick(e.value, locale) })),
    ...(product.specs.weight ? [{ key: "weight", label: t.specs.weight, value: `${formatNumber(product.specs.weight, locale)}\u00a0${t.specs.units.kg}` }] : []),
  ];
  const offroad = product.kind === "dirtbike";
  const fastRoad = vehicle && !offroad && ((product.specs.speed ?? 0) > 25 || (strongestPower(product.specs) ?? 0) > 500);

  const structured = {
    "@context": "https://schema.org", "@type": "Product", name, description: pick(product.summary, locale), sku: product.variants[0].sku,
    image: gallery.filter((g) => g.type === "image").map((g) => absolute(g.url)), ...(product.brand && { brand: { "@type": "Brand", name: product.brand.name } }),
    offers: product.variants.map((v) => ({
      "@type": "Offer", sku: v.sku, price: v.price, priceCurrency: "MDL", availability: `https://schema.org/${v.stock > 0 ? "InStock" : "OutOfStock"}`, url: absolute(`/${locale}/product/${slug}`),
    })),
    ...(product.rating !== null && { aggregateRating: { "@type": "AggregateRating", ratingValue: product.rating, reviewCount: product.ratingCount } }),
  };

  return (
    <div className="pt-5">
      {!product.isDemo && <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd(structured) }} />}
      <div className="shell">
        <Breadcrumbs locale={locale} items={[{ label: t.shop.title, href: "/shop" }, { label: pick(product.category.name, locale), href: `/shop/${product.category.slug}` }, { label: name }]} />
        <div className="pt-4 lg:pt-6">
          <ProductTop
            name={name} variants={product.variants} compareAt={product.compareAt} gallery={gallery}
            head={
              <>
                <div className="flex flex-wrap items-center gap-2.5">
                  {product.brand && <Link href={`/${locale}/shop?brand=${product.brand.slug}`} className="link mr-1 text-mist">{product.brand.name}</Link>}
                  <Badges product={product} locale={locale} />
                </div>
                <h1 className="mt-3 text-[clamp(2.75rem,5vw,4.5rem)] font-extrabold">{name}</h1>
                {product.rating !== null && (
                  <a href={`#reviews-${product.slug}`} className="mt-3 inline-flex items-center gap-2 text-sm text-mist hover:text-white">
                    <Stars value={product.rating} label={fill(t.reviews.average, { n: formatNumber(product.rating, locale, 1) })} />{plural(t.reviews.count, product.ratingCount, locale)}
                  </a>
                )}
                <p className="mt-4 text-lg text-mist">{pick(product.summary, locale)}</p>
                {vehicle && specs.length > 0 && (
                  <dl className="mt-7 grid grid-cols-4 border-y border-line py-5">
                    {specs.map((spec) => (
                      <div key={spec.label} className="flex flex-col-reverse justify-end gap-1.5">
                        <dt className="text-xs text-fog sm:text-sm">{spec.label}</dt>
                        <dd className="num text-[clamp(1.9rem,7.5vw,2.75rem)]">{spec.value}<span className="ml-0.5 text-[0.45em] font-medium text-mist">{spec.unit}</span></dd>
                      </div>
                    ))}
                  </dl>
                )}
              </>
            }
            actions={
              <div className="mt-3 flex gap-3 *:flex-1">
                <WishButton productId={product.id} name={name} variant="button" />
                {vehicle && <CompareButton slug={slug} name={name} variant="button" />}
              </div>
            }
            facts={
              <>
                <ul className="mt-7 space-y-2.5 border-t border-line pt-6 text-[0.9375rem] text-mist [&_svg]:mt-0.5 [&_svg]:size-5 [&_svg]:shrink-0 [&>li]:flex [&>li]:gap-3">
                  {cityPrice !== null && <li><Truck aria-hidden /><span><Rich text={p.deliveryFrom} price={cityPrice === 0 ? t.cart.free.toLowerCase() : <Money value={cityPrice} {...context} />} />. <Link href={`/${locale}/shipping`} className="link">{p.deliveryOther}</Link></span></li>}
                  {commerce.pickup_enabled && <li><MapPin aria-hidden />{p.pickup}</li>}
                  <li><CalendarDays aria-hidden /><Link href={`/${locale}/returns`} className="link">{p.returns}</Link></li>
                  <li><ShieldCheck aria-hidden /><Link href={`/${locale}/warranty`} className="link">{product.warrantyMonths ? fill(p.warranty, { n: product.warrantyMonths }) : p.warrantyLink}</Link></li>
                </ul>
                {(offroad || fastRoad || product.isDemo) && (
                  <div className="mt-6 space-y-3 rounded-md bg-slate p-4 text-sm text-mist">
                    {(offroad || fastRoad) && <p className="flex gap-3"><Info className="mt-px size-4 shrink-0 text-warn" aria-hidden />{offroad ? p.offroadNote : p.roadNote}</p>}
                    {product.isDemo && <p className="flex gap-3"><Info className="mt-px size-4 shrink-0" aria-hidden />{t.demo.note}</p>}
                  </div>
                )}
              </>
            }
          />
        </div>
      </div>

      {(pick(product.description, locale) || rows.length > 0) && (
        <div className="shell grid items-start gap-x-16 gap-y-14 pt-20 lg:pt-28 lg:has-[section+section]:grid-cols-2">
          {pick(product.description, locale) && (
            <section aria-labelledby="about" className="lg:sticky lg:top-28">
              <h2 id="about" className="mb-6 text-[clamp(2.25rem,4.5vw,3.5rem)]">{p.description}</h2>
              <Markdown source={pick(product.description, locale)} className="text-lg text-paper" />
              {product.specs.range && <p className="mt-6 max-w-prose border-l-2 border-line-strong pl-4 text-mist">{fill(p.realRange, { km: realRange(product.specs.range) })}. <AskButton question="" /></p>}
            </section>
          )}
          {rows.length > 0 && (
            <section aria-labelledby="specs">
              <h2 id="specs" className="mb-6 text-[clamp(2.25rem,4.5vw,3.5rem)]">{p.specs}</h2>
              <SpecTable rows={rows} notPublished={p.notPublished} />
            </section>
          )}
        </div>
      )}

      {fits && (fits.vehicles.length > 0 || fits.kinds.length > 0) && (
        <Section title={p.fitsVehicle}>
          {fits.kinds.length > 0 && <p className="mb-6 text-lg text-mist">{fill(p.fitsKind, { kinds: fits.kinds.map((k) => t.kindsPlural[k].toLowerCase()).join(", ") })}</p>}
          {fits.vehicles.length > 0 && <ProductRow products={fits.vehicles.slice(0, 4)} {...context} />}
        </Section>
      )}
      {accessories.length > 0 && <Section title={p.fits}><ProductRow products={accessories} {...context} /></Section>}
      <Section title={t.reviews.title}><div id={`reviews-${product.slug}`}><Reviews product={product} locale={locale} /></div></Section>
      {vehicle && similar.length > 0 && <Section title={p.similar}><ProductRow products={similar} {...context} /></Section>}
    </div>
  );
}
