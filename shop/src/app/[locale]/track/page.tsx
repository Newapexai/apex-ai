import type { Metadata } from "next";
import { TrackForm } from "@/components/account/track-form";
import { PageHead } from "@/components/ui/page-head";
import { getDictionary } from "@/i18n";
import type { Locale } from "@/i18n/config";
import { pageMeta } from "@/lib/seo";

export async function generateMetadata({ params }: PageProps<"/[locale]/track">): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  const t = getDictionary(locale).track;
  return pageMeta(locale, "/track", { title: t.title, description: t.text });
}

export default async function TrackPage({ params }: PageProps<"/[locale]/track">) {
  const t = getDictionary((await params).locale as Locale).track;
  return <div className="shell"><PageHead title={t.title} text={t.text} /><TrackForm /></div>;
}
