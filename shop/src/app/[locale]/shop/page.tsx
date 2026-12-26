import type { Metadata } from "next";
import { ShopView } from "@/components/shop/shop-view";
import { getDictionary } from "@/i18n";
import type { Locale } from "@/i18n/config";
import { pageMeta } from "@/lib/seo";

export async function generateMetadata({ params }: PageProps<"/[locale]/shop">): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  const t = getDictionary(locale);
  return pageMeta(locale, "/shop", { title: t.meta.shopTitle, description: t.meta.description });
}

export default async function ShopPage({ params, searchParams }: PageProps<"/[locale]/shop">) {
  return <ShopView locale={(await params).locale as Locale} searchParams={searchParams} />;
}
