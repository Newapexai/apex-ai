import { notFound } from "next/navigation";
import { Markdown } from "@/components/ui/markdown";
import { PageHead } from "@/components/ui/page-head";
import { getDictionary } from "@/i18n";
import { fill, type Locale, pick } from "@/i18n/config";
import { formatDate } from "@/lib/format";
import { parseBlocks } from "@/lib/markdown";
import { pageMeta } from "@/lib/seo";
import { getPage } from "@/lib/settings";

export async function contentMeta(locale: Locale, slug: string) {
  const page = await getPage(slug);
  if (!page) return {};
  const first = parseBlocks(pick(page.body, locale)).find((b) => b.type === "paragraph");
  return pageMeta(locale, `/${slug}`, { title: pick(page.title, locale), description: first?.type === "paragraph" ? first.text.slice(0, 160) : undefined });
}

/** A page whose text is edited in the admin dashboard. `children` go between the title and the text. */
export async function ContentPage({ locale, slug, dated = false, children }: { locale: Locale; slug: string; dated?: boolean; children?: React.ReactNode }) {
  const page = await getPage(slug);
  if (!page) notFound();
  const t = getDictionary(locale).common;
  const body = pick(page.body, locale);
  const headings = parseBlocks(body, slug).filter((b) => b.type === "heading");
  return (
    <div className="shell">
      <PageHead title={pick(page.title, locale)}>{dated && <p className="mt-4 text-sm text-fog">{fill(t.updated, { date: formatDate(page.updatedAt, locale) })}</p>}</PageHead>
      {children}
      <div className="grid gap-10 border-t border-line pt-8 lg:grid-cols-[16rem_minmax(0,1fr)] lg:gap-16">
        <nav aria-label={t.contents} className="max-lg:hidden">
          <ul className="sticky top-28 space-y-1 text-[0.9375rem] text-mist">{headings.map((h) => <li key={h.id}><a href={`#${h.id}`} className="inline-block py-1.5 hover:text-white">{h.text}</a></li>)}</ul>
        </nav>
        <Markdown source={body} prefix={slug} className="[&>h2:first-child]:pt-0" />
      </div>
    </div>
  );
}
