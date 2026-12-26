import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ShopView } from "@/components/shop/shop-view";
import { type Locale, pick } from "@/i18n/config";
import { getCatalog } from "@/lib/catalog/queries";
import { pageMeta } from "@/lib/seo";

/** Known pages are prerendered. An unknown address waits for the server, so it can answer with a real 404. */
export const instant = false;

export async function generateStaticParams() {
  const { categories } = await getCatalog();
  return categories.length ? categories.map((c) => ({ category: c.slug })) : [{ category: "none" }];
}

const find = async (slug: string) => (await getCatalog()).categories.find((c) => c.slug === slug);

export async function generateMetadata({ params }: PageProps<"/[locale]/shop/[category]">): Promise<Metadata> {
  const { locale, category: slug } = await params;
  const category = await find(slug);
  if (!category) return {};
  return pageMeta(locale as Locale, `/shop/${slug}`, { title: pick(category.name, locale as Locale), description: pick(category.description, locale as Locale), image: category.imageUrl ?? undefined });
}

export default async function CategoryPage({ params, searchParams }: PageProps<"/[locale]/shop/[category]">) {
  const { locale, category: slug } = await params;
  const category = await find(slug);
  if (!category) notFound();
  return <ShopView locale={locale as Locale} category={category} searchParams={searchParams} />;
}
