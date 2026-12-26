import { ChevronRight } from "lucide-react";
import Link from "next/link";
import { getDictionary } from "@/i18n";
import type { Locale } from "@/i18n/config";
import { absolute, jsonLd } from "@/lib/seo";

export function Breadcrumbs({ locale, items }: { locale: Locale; items: { label: string; href?: string }[] }) {
  const t = getDictionary(locale);
  const all = [{ label: t.nav.home, href: "" }, ...items];
  const data = {
    "@context": "https://schema.org", "@type": "BreadcrumbList",
    itemListElement: all.map((item, i) => ({ "@type": "ListItem", position: i + 1, name: item.label, ...(item.href !== undefined && { item: absolute(`/${locale}${item.href}`) }) })),
  };
  return (
    <nav aria-label={t.nav.home} className="text-sm text-fog">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd(data) }} />
      <ol className="flex items-center gap-x-1.5 whitespace-nowrap max-sm:[&:has(li:nth-child(3))>li:last-child]:hidden">
        {all.map((item, i) => (
          <li key={i} className="flex min-h-8 items-center gap-1.5">
            {i > 0 && <ChevronRight className="size-3.5" aria-hidden />}
            {item.href === undefined ? <span aria-current="page">{item.label}</span> : <Link href={`/${locale}${item.href}`} className="hover:text-white">{item.label}</Link>}
          </li>
        ))}
      </ol>
    </nav>
  );
}
