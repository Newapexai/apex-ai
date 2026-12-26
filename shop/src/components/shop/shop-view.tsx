import Link from "next/link";
import { Suspense } from "react";
import { ProductCard } from "@/components/product/card";
import { Breadcrumbs } from "@/components/ui/breadcrumbs";
import { Empty, PageHead } from "@/components/ui/page-head";
import { getDictionary } from "@/i18n";
import { fill, type Locale, pick } from "@/i18n/config";
import { applyFilters, facetsFor, parseFilters, type SearchParams } from "@/lib/catalog/filter";
import { getCatalog } from "@/lib/catalog/queries";
import type { Category } from "@/lib/catalog/types";
import { getSettings } from "@/lib/settings";
import { ShopFrame } from "./shop-frame";

type Props = { locale: Locale; category?: Category; searchParams: Promise<SearchParams> };

export async function ShopView({ locale, category, searchParams }: Props) {
  const t = getDictionary(locale);
  const { categories, products } = await getCatalog();
  const tab = "inline-flex min-h-11 items-center gap-2 border-b-2 px-1 text-[0.9375rem] whitespace-nowrap transition-colors";
  const tabs = [{ href: "/shop", label: t.shop.all, count: products.length, active: !category }, ...categories.map((c) => ({ href: `/shop/${c.slug}`, label: pick(c.name, locale), count: products.filter((p) => p.category.slug === c.slug).length, active: c.id === category?.id }))];
  return (
    <div className="shell pt-5">
      <Breadcrumbs locale={locale} items={category ? [{ label: t.shop.title, href: "/shop" }, { label: pick(category.name, locale) }] : [{ label: t.shop.title }]} />
      <PageHead title={category ? pick(category.name, locale) : t.shop.title} text={category ? pick(category.description, locale) : undefined} />
      <nav aria-label={t.shop.category} className="scrollbar-none -mx-[clamp(1rem,4vw,3rem)] overflow-x-auto px-[clamp(1rem,4vw,3rem)]">
        <ul className="flex gap-6">
          {tabs.map((item) => (
            <li key={item.href}>
              <Link href={`/${locale}${item.href}`} aria-current={item.active ? "page" : undefined} className={`${tab} ${item.active ? "border-signal text-white" : "border-transparent text-mist hover:text-white"}`}>
                {item.label}<span className="text-sm text-fog">{item.count}</span>
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      <Suspense fallback={<GridSkeleton />}><Results locale={locale} category={category} searchParams={searchParams} /></Suspense>
    </div>
  );
}

async function Results({ locale, category, searchParams }: Props) {
  const t = getDictionary(locale);
  const [{ products }, { commerce }, params] = await Promise.all([getCatalog(), getSettings(), searchParams]);
  const filters = parseFilters(params);
  const pool = category ? products.filter((p) => p.category.slug === category.slug) : products;
  const results = applyFilters(pool, filters);
  return (
    <ShopFrame filters={filters} facets={facetsFor(pool, filters)} total={results.length}>
      {filters.q && <h2 className="mb-6 text-3xl">{fill(t.shop.query, { q: filters.q })}</h2>}
      {results.length ? (
        <ul className="grid grid-cols-2 gap-x-3 gap-y-9 sm:gap-x-5 lg:gap-x-6 lg:gap-y-14 xl:grid-cols-3">
          {results.map((product, i) => (
            <li key={product.id}><ProductCard product={product} locale={locale} rate={commerce.eur_rate} priority={i < 2} sizes="(min-width: 1280px) 22rem, 46vw" /></li>
          ))}
        </ul>
      ) : (
        <Empty title={t.shop.noResults} text={t.shop.noResultsText}><Link href={`/${locale}/shop`} className="btn btn-ghost">{t.shop.all}</Link></Empty>
      )}
    </ShopFrame>
  );
}

function GridSkeleton() {
  return (
    <div aria-hidden className="mt-4 grid grid-cols-2 gap-x-3 gap-y-9 border-t border-line pt-16 lg:ml-[19rem] lg:gap-x-6 xl:grid-cols-3">
      {Array.from({ length: 6 }, (_, i) => <div key={i}><div className="aspect-square rounded-lg bg-slate" /><div className="mt-4 h-7 w-2/3 rounded-sm bg-slate" /><div className="mt-3 h-5 w-1/3 rounded-sm bg-slate" /></div>)}
    </div>
  );
}
