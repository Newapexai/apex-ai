import { Plus } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { AskButton } from "@/components/site/assistant";
import { Markdown } from "@/components/ui/markdown";
import { PageHead } from "@/components/ui/page-head";
import { getDictionary } from "@/i18n";
import { type Locale, pick } from "@/i18n/config";
import { jsonLd, pageMeta } from "@/lib/seo";
import { getFaq } from "@/lib/settings";

export async function generateMetadata({ params }: PageProps<"/[locale]/faq">): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  return pageMeta(locale, "/faq", { title: getDictionary(locale).footer.faq });
}

export default async function FaqPage({ params }: PageProps<"/[locale]/faq">) {
  const locale = (await params).locale as Locale;
  const t = getDictionary(locale);
  const items = (await getFaq()).map((f) => ({ id: f.id, question: pick(f.question, locale), answer: pick(f.answer, locale) }));
  const schema = { "@context": "https://schema.org", "@type": "FAQPage", mainEntity: items.map((f) => ({ "@type": "Question", name: f.question, acceptedAnswer: { "@type": "Answer", text: f.answer } })) };
  return (
    <div className="shell">
      <PageHead title={t.footer.faq} />
      <div className="border-t border-line">
        {items.map((f) => (
          <details key={f.id} className="group border-b border-line">
            <summary className="flex min-h-16 cursor-pointer list-none items-center justify-between gap-6 py-4 [&::-webkit-details-marker]:hidden">
              <h2 className="text-[1.6rem] sm:text-[1.9rem]">{f.question}</h2>
              <Plus className="size-6 shrink-0 text-fog transition-transform duration-200 group-open:rotate-45" aria-hidden />
            </summary>
            <Markdown source={f.answer} className="pb-6" />
          </details>
        ))}
      </div>
      <div className="mt-10 flex flex-wrap gap-3"><Link href={`/${locale}/contact`} className="btn btn-primary">{t.contact.title}</Link><AskButton className="btn btn-ghost" /></div>
      {items.length > 0 && <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd(schema) }} />}
    </div>
  );
}
