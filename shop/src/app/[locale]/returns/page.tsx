import type { Metadata } from "next";
import { contentMeta, ContentPage } from "@/components/site/content-page";
import type { Locale } from "@/i18n/config";

export const generateMetadata = async ({ params }: PageProps<"/[locale]/returns">): Promise<Metadata> => contentMeta((await params).locale as Locale, "returns");

export default async function ReturnsPage({ params }: PageProps<"/[locale]/returns">) {
  return <ContentPage locale={(await params).locale as Locale} slug="returns" />;
}
