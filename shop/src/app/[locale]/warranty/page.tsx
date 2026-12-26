import type { Metadata } from "next";
import { contentMeta, ContentPage } from "@/components/site/content-page";
import type { Locale } from "@/i18n/config";

export const generateMetadata = async ({ params }: PageProps<"/[locale]/warranty">): Promise<Metadata> => contentMeta((await params).locale as Locale, "warranty");

export default async function WarrantyPage({ params }: PageProps<"/[locale]/warranty">) {
  return <ContentPage locale={(await params).locale as Locale} slug="warranty" />;
}
