import type { Metadata } from "next";
import { contentMeta, ContentPage } from "@/components/site/content-page";
import type { Locale } from "@/i18n/config";

export const generateMetadata = async ({ params }: PageProps<"/[locale]/about">): Promise<Metadata> => contentMeta((await params).locale as Locale, "about");

export default async function AboutPage({ params }: PageProps<"/[locale]/about">) {
  return <ContentPage locale={(await params).locale as Locale} slug="about" />;
}
