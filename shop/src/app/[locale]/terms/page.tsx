import type { Metadata } from "next";
import { contentMeta, ContentPage } from "@/components/site/content-page";
import type { Locale } from "@/i18n/config";

export const generateMetadata = async ({ params }: PageProps<"/[locale]/terms">): Promise<Metadata> => contentMeta((await params).locale as Locale, "terms");

export default async function TermsPage({ params }: PageProps<"/[locale]/terms">) {
  return <ContentPage locale={(await params).locale as Locale} slug="terms" dated />;
}
