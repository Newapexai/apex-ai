import type { Metadata } from "next";
import { defaultLocale, type Locale, locales } from "@/i18n/config";
import { SITE_URL } from "./supabase/env";

export const absolute = (path: string) => (path.startsWith("http") ? path : `${SITE_URL}${path}`);

/** Title, canonical address, language versions and sharing card. `path` is without the locale. */
export function pageMeta(locale: Locale, path: string, meta: { title: string; description?: string; image?: string; index?: boolean }): Metadata {
  const images = [meta.image ?? "/hero/og.jpg"];
  return {
    title: meta.title,
    description: meta.description,
    alternates: {
      canonical: `/${locale}${path}`,
      languages: { ...Object.fromEntries(locales.map((l) => [l, `/${l}${path}`])), "x-default": `/${defaultLocale}${path}` },
    },
    openGraph: { title: meta.title, description: meta.description, url: `/${locale}${path}`, images, type: "website", locale: { ro: "ro_MD", ru: "ru_MD", en: "en_GB" }[locale] },
    twitter: { card: "summary_large_image", title: meta.title, description: meta.description, images },
    robots: meta.index === false ? { index: false, follow: true } : undefined,
  };
}

/** JSON for a <script type="application/ld+json">; "<" is escaped so data cannot close the tag. */
export const jsonLd = (data: object) => JSON.stringify(data).replaceAll("<", "\\u003c");
