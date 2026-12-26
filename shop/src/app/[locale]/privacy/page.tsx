import type { Metadata } from "next";
import { contentMeta, ContentPage } from "@/components/site/content-page";
import type { Locale } from "@/i18n/config";

export const generateMetadata = async ({ params }: PageProps<"/[locale]/privacy">): Promise<Metadata> => contentMeta((await params).locale as Locale, "privacy");

export default async function PrivacyPage({ params }: PageProps<"/[locale]/privacy">) {
  return <ContentPage locale={(await params).locale as Locale} slug="privacy" dated />;
}
