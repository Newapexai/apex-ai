import Image from "next/image";
import Link from "next/link";
import { Money } from "@/components/ui/price";
import { Rich } from "@/components/ui/rich";
import { Stars } from "@/components/ui/stars";
import { getDictionary } from "@/i18n";
import { fill, type Locale, pick, plural } from "@/i18n/config";
import { keySpecs } from "@/lib/catalog/specs";
import { isVehicle, type Product } from "@/lib/catalog/types";
import { formatNumber } from "@/lib/format";
import { CompareButton, WishButton } from "./list-buttons";

export type CardContext = { locale: Locale; rate: number };

export function Availability({ product, locale, className = "" }: { product: Pick<Product, "stock" | "variants">; locale: Locale; className?: string }) {
  const t = getDictionary(locale).product;
  const low = Math.max(...product.variants.map((v) => v.low));
  const state = product.stock === 0 ? "out" : product.stock <= low ? "low" : "in";
  return (
    <p className={`flex items-center gap-2 text-sm ${state === "out" ? "text-fog" : "text-mist"} ${className}`}>
      <span aria-hidden className={`size-2 rounded-full ${{ out: "border border-fog", low: "bg-warn", in: "bg-ok" }[state]}`} />
      {state === "out" ? t.outOfStock : state === "low" ? plural(t.lowStock, product.stock, locale) : t.inStock}
    </p>
  );
}

export function PriceTag({ product, locale, rate, size = "text-2xl" }: { product: Product; size?: string } & CardContext) {
  const t = getDictionary(locale).product;
  const price = <Money value={product.price} rate={rate} locale={locale} />;
  return (
    <p className={`num flex flex-wrap items-baseline gap-x-2.5 gap-y-1 ${size}`}>
      {product.compareAt && <span className="sr-only">{t.now}</span>}
      <span>{product.hasPriceRange ? <Rich text={t.from} price={price} /> : price}</span>
      {product.compareAt && (
        <>
          <span className="sr-only">{t.was}</span>
          <s className="text-[0.72em] font-medium text-fog decoration-signal"><Money value={product.compareAt} rate={rate} locale={locale} /></s>
        </>
      )}
    </p>
  );
}

export function Badges({ product, locale }: { product: Product; locale: Locale }) {
  const t = getDictionary(locale);
  const badge = "rounded-sm px-1.5 py-1 text-xs leading-none font-semibold";
  return (
    <>
      {product.compareAt && <span className={`${badge} bg-signal-solid text-white`}>−{Math.round((1 - product.price / product.compareAt) * 100)}%</span>}
      {product.isDemo && <span className={`${badge} bg-ink text-white`}>{t.demo.badge}</span>}
    </>
  );
}

/** Kept light: photo, name, the figures that decide, price and stock. The whole card is one link. */
export function ProductCard({ product, locale, rate, priority = false, sizes }: { product: Product; priority?: boolean; sizes?: string } & CardContext) {
  const t = getDictionary(locale);
  const name = pick(product.name, locale);
  const [photo, second] = product.media.filter((m) => m.type === "image");
  const specs = keySpecs(product.specs, locale, t).slice(0, 3);
  const imageSizes = sizes ?? "(min-width: 1024px) 22rem, (min-width: 640px) 45vw, 92vw";
  return (
    <article className="group @container relative flex h-full flex-col">
      <div className="studio relative aspect-square overflow-hidden rounded-lg">
        {photo && (
          <Image src={photo.url} alt="" fill priority={priority} sizes={imageSizes}
            className={`transition-[scale,opacity] duration-500 ease-out group-hover:scale-[1.04] ${photo.fit === "cover" ? "object-cover" : "object-contain p-[7%] mix-blend-multiply"} ${product.stock === 0 ? "opacity-55" : ""}`} />
        )}
        {second?.fit === "cover" && (
          <Image src={second.url} alt="" fill sizes={imageSizes} loading="lazy"
            className="object-cover opacity-0 transition-opacity duration-500 group-hover:opacity-100 max-lg:hidden motion-reduce:hidden" />
        )}
        <div className="absolute top-2.5 left-2.5 flex flex-wrap gap-1.5 pr-14"><Badges product={product} locale={locale} /></div>
      </div>
      <div className="flex flex-1 flex-col pt-4">
        {product.brand && <p className="text-sm text-fog">{product.brand.name}</p>}
        <h3 className="mt-0.5 text-[1.4rem] @3xs:text-[1.65rem]">
          <Link href={`/${locale}/product/${product.slug}`} className="rounded-sm after:absolute after:inset-0 after:content-['']">{name}</Link>
        </h3>
        {product.rating !== null && (
          <p className="mt-2 flex items-center gap-2 text-sm text-mist">
            <Stars value={product.rating} label={fill(t.reviews.average, { n: formatNumber(product.rating, locale, 1) })} />
            <span aria-hidden>{product.ratingCount}</span>
          </p>
        )}
        {isVehicle(product.kind) && specs.length > 0 ? (
          <dl className="mt-3 flex gap-4 @3xs:gap-5">
            {specs.map((spec, i) => (
              <div key={spec.label} className={`flex flex-col-reverse ${i === 2 ? "@max-3xs:hidden" : ""}`}>
                <dt className="text-xs text-fog">{spec.label}</dt>
                <dd className="num text-[1.35rem]">{spec.value}<span className="ml-0.5 text-sm font-medium text-mist">{spec.unit}</span></dd>
              </div>
            ))}
          </dl>
        ) : (
          <p className="mt-2 line-clamp-2 text-[0.9375rem] text-mist">{pick(product.summary, locale)}</p>
        )}
        <div className="mt-auto space-y-2 pt-4">
          <PriceTag product={product} locale={locale} rate={rate} size="text-[1.35rem] @3xs:text-2xl" />
          <Availability product={product} locale={locale} />
        </div>
      </div>
      <div className="absolute top-2 right-2 flex flex-col gap-1.5">
        <WishButton productId={product.id} name={name} />
        {isVehicle(product.kind) && <CompareButton slug={product.slug} name={name} />}
      </div>
    </article>
  );
}

/** One row that scrolls sideways on phones and is a grid on larger screens. */
export function ProductRow({ products, ...context }: { products: Product[] } & CardContext) {
  return (
    <ul className="scrollbar-none -mx-[clamp(1rem,4vw,3rem)] flex snap-x snap-mandatory scroll-px-[clamp(1rem,4vw,3rem)] gap-4 overflow-x-auto px-[clamp(1rem,4vw,3rem)] pb-2 lg:mx-0 lg:grid lg:grid-cols-4 lg:gap-6 lg:overflow-visible lg:px-0">
      {products.map((product) => (
        <li key={product.id} className="w-[72vw] max-w-72 shrink-0 snap-start lg:w-auto lg:max-w-none">
          <ProductCard product={product} {...context} sizes="(min-width: 1024px) 22vw, 72vw" />
        </li>
      ))}
    </ul>
  );
}
