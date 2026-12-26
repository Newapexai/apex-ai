import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { Suspense } from "react";
import { Availability, PriceTag } from "@/components/product/card";
import { AddVehicle, CompareFallback, RemoveVehicle, ShareComparison } from "@/components/product/compare-controls";
import { Empty, PageHead } from "@/components/ui/page-head";
import { getDictionary } from "@/i18n";
import { type Locale, pick } from "@/i18n/config";
import { getCatalog } from "@/lib/catalog/queries";
import { specRow, type SpecRow, vehicleSpecKeys } from "@/lib/catalog/specs";
import { isVehicle, vehicleKinds } from "@/lib/catalog/types";
import { pageMeta } from "@/lib/seo";
import { getSettings } from "@/lib/settings";

type Props = PageProps<"/[locale]/compare">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  const t = getDictionary(locale).compare;
  return pageMeta(locale, "/compare", { title: t.title, index: false });
}

export default async function ComparePage({ params, searchParams }: Props) {
  const locale = (await params).locale as Locale;
  const t = getDictionary(locale).compare;
  return (
    <div className="shell">
      <PageHead title={t.title} text={t.text} />
      <Suspense fallback={<div aria-hidden className="h-[40rem]" />}><Comparison locale={locale} searchParams={searchParams} /></Suspense>
    </div>
  );
}

/** Index of the best column in a row, or none when values are equal or only one is known. */
function best(cells: SpecRow[]): Set<number> {
  const scores = cells.map((c) => (c.value === null ? null : (c.score ?? null)));
  const known = scores.filter((s): s is number => s !== null);
  if (known.length < 2 || new Set(known).size === 1) return new Set();
  const top = cells[0].better === "low" ? Math.min(...known) : Math.max(...known);
  return new Set(scores.flatMap((s, i) => (s === top ? [i] : [])));
}

async function Comparison({ locale, searchParams }: { locale: Locale; searchParams: Props["searchParams"] }) {
  const query = await searchParams;
  const t = getDictionary(locale);
  const c = t.compare;
  const [{ products }, { commerce }] = await Promise.all([getCatalog(), getSettings()]);
  const vehicles = products.filter((p) => isVehicle(p.kind));
  const slugs = [...new Set(String(query.p ?? "").split(","))];
  const chosen = slugs.flatMap((slug) => vehicles.find((p) => p.slug === slug) ?? []).slice(0, 4);
  const current = chosen.map((p) => p.slug);
  const options = vehicleKinds.map((kind) => ({ group: t.kindsPlural[kind], items: vehicles.filter((p) => p.kind === kind).map((p) => ({ slug: p.slug, name: pick(p.name, locale) })) }));
  const add = <AddVehicle slugs={current} options={options} />;

  if (!chosen.length) {
    const empty = <Empty title={c.empty} text={c.emptyText}><div className="w-full max-w-sm">{add}</div><Link href={`/${locale}/shop`} className="btn btn-primary">{t.common.toShop}</Link></Empty>;
    // An address that names vehicles we do not have must not jump back to itself.
    return query.p ? empty : <CompareFallback>{empty}</CompareFallback>;
  }
  const priceRow: SpecRow[] = chosen.map((p) => ({ key: "price", label: c.price, value: String(p.price), score: p.price, better: "low" }));
  const rows = vehicleSpecKeys.map((key) => chosen.map((p) => specRow(key, p.specs, locale, t))).filter((cells) => cells.some((cell) => cell.value !== null));
  const cell = "border-b border-line px-3 py-3.5 text-left align-top sm:px-4";
  const mark = <span className="mt-1 block text-xs font-medium text-ok">{c.best}</span>;
  return (
    <div className="comparison">
      <div className="mb-6 flex flex-wrap items-end gap-x-6 gap-y-4">
        {chosen.length < 4 && <div className="w-full max-w-xs">{add}</div>}
        {chosen.length > 1 && <label className="flex min-h-11 items-center gap-3"><input type="checkbox" className="check" data-only-differences="" />{c.onlyDiff}</label>}
        <div className="sm:ml-auto"><ShareComparison /></div>
      </div>
      {/* The filter is plain CSS on the checkbox above, so the table stays on the server. */}
      <div className="scrollbar-thin -mx-[clamp(1rem,4vw,3rem)] overflow-x-auto px-[clamp(1rem,4vw,3rem)]" tabIndex={0} role="region" aria-label={c.title}>
        <table className="w-full table-fixed border-collapse" style={{ minWidth: `${7 + chosen.length * 10}rem` }}>
          <colgroup><col className="w-28 sm:w-44" />{chosen.map((p) => <col key={p.id} />)}</colgroup>
          <thead>
            <tr>
              <td className="border-b border-line" />
              {chosen.map((p) => {
                const photo = p.media.find((m) => m.type === "image");
                const name = pick(p.name, locale);
                return (
                  <th key={p.id} scope="col" className={`${cell} font-normal`}>
                    <div className="studio relative mb-4 aspect-square max-w-64 overflow-hidden rounded-lg">
                      {photo && <Image src={photo.url} alt="" fill sizes="256px" className={photo.fit === "cover" ? "object-cover" : "object-contain p-[7%] mix-blend-multiply"} />}
                      <RemoveVehicle slug={p.slug} slugs={current} name={name} />
                    </div>
                    {p.brand && <span className="block text-sm text-fog">{p.brand.name}</span>}
                    <Link href={`/${locale}/product/${p.slug}`} className="num text-[1.4rem] underline-offset-4 hover:underline sm:text-[1.65rem]">{name}</Link>
                    {p.isDemo && <span className="mt-1 block text-xs text-fog">{t.demo.badge}</span>}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row" className={`${cell} sticky left-0 z-10 bg-ink text-sm font-normal text-mist`}>{c.price}</th>
              {chosen.map((p, i) => <td key={p.id} className={cell}><PriceTag product={p} locale={locale} rate={commerce.eur_rate} size="text-xl sm:text-2xl" />{best(priceRow).has(i) && mark}</td>)}
            </tr>
            <tr>
              <th scope="row" className={`${cell} sticky left-0 z-10 bg-ink text-sm font-normal text-mist`}>{c.availability}</th>
              {chosen.map((p) => <td key={p.id} className={cell}><Availability product={p} locale={locale} /></td>)}
            </tr>
            {rows.map((cells) => {
              const winners = best(cells);
              return (
                <tr key={cells[0].key} data-same={chosen.length > 1 && new Set(cells.map((x) => x.value)).size === 1 ? "" : undefined}>
                  <th scope="row" className={`${cell} sticky left-0 z-10 bg-ink text-sm font-normal text-mist`}>{cells[0].label}</th>
                  {cells.map((x, i) => <td key={i} className={`${cell} ${x.value === null ? "text-sm text-fog" : winners.has(i) ? "font-semibold" : ""}`}>{x.value ?? t.product.notPublished}{winners.has(i) && mark}</td>)}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
