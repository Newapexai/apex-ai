import type { MetadataRoute } from "next";
import { defaultLocale, locales } from "@/i18n/config";
import { getCatalog } from "@/lib/catalog/queries";
import { absolute } from "@/lib/seo";

const pages = ["", "/shop", "/about", "/contact", "/faq", "/shipping", "/returns", "/warranty", "/terms", "/privacy"];

/** Sample products are left out: they are not for sale and must not appear in search engines. */
export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const { categories, products } = await getCatalog();
  const entry = (path: string, lastModified?: string): MetadataRoute.Sitemap =>
    locales.map((locale) => ({
      url: absolute(`/${locale}${path}`),
      lastModified,
      alternates: { languages: { ...Object.fromEntries(locales.map((l) => [l, absolute(`/${l}${path}`)])), "x-default": absolute(`/${defaultLocale}${path}`) } },
    }));
  return [
    ...pages.flatMap((path) => entry(path)),
    ...categories.flatMap((c) => entry(`/shop/${c.slug}`)),
    ...products.filter((p) => !p.isDemo).flatMap((p) => entry(`/product/${p.slug}`, p.updatedAt)),
  ];
}
