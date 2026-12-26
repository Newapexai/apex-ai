import type { Metadata, Viewport } from "next";
import { notFound } from "next/navigation";
import "../globals.css";
import { Assistant } from "@/components/site/assistant";
import { CompareBar } from "@/components/site/compare-bar";
import { Footer } from "@/components/site/footer";
import { Header } from "@/components/site/header";
import { WishlistSync } from "@/components/site/wishlist-sync";
import { InlineScript } from "@/components/ui/inline-script";
import { Toaster } from "@/components/ui/toaster";
import { getDictionary } from "@/i18n";
import { I18nProvider } from "@/i18n/client";
import { isLocale, locales } from "@/i18n/config";
import { type ClientDictionary, clientSections } from "@/i18n/sections";
import { currencyScript } from "@/lib/currency-script";
import { fontClasses } from "@/lib/fonts";
import { getSettings } from "@/lib/settings";
import { SITE_URL } from "@/lib/supabase/env";

export const generateStaticParams = () => locales.map((locale) => ({ locale }));

export const viewport: Viewport = { themeColor: "#0a0a0b", colorScheme: "dark" };

export async function generateMetadata({ params }: LayoutProps<"/[locale]">): Promise<Metadata> {
  const { locale } = await params;
  if (!isLocale(locale)) return {};
  const { store } = await getSettings();
  return {
    metadataBase: new URL(SITE_URL),
    title: { default: store.name, template: `%s | ${store.name}` },
    description: getDictionary(locale).meta.description,
    applicationName: store.name,
    openGraph: { siteName: store.name, type: "website", images: ["/hero/og.jpg"] },
    formatDetection: { telephone: false },
  };
}

export default async function StoreLayout({ children, params }: LayoutProps<"/[locale]">) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const t = getDictionary(locale);
  const { commerce } = await getSettings();
  const clientText = Object.fromEntries(clientSections.map((key) => [key, t[key]])) as ClientDictionary;
  return (
    <html lang={locale} className={fontClasses} suppressHydrationWarning>
      <body className="flex min-h-dvh flex-col">
        <InlineScript html={currencyScript} />
        <I18nProvider locale={locale} t={clientText} eurRate={commerce.eur_rate} demoMode={commerce.demo_mode}>
          <Header />
          <main id="main" tabIndex={-1} className="flex-1 outline-none">{children}</main>
          <Footer />
          <CompareBar />
          <Assistant />
          <Toaster />
          <WishlistSync />
        </I18nProvider>
      </body>
    </html>
  );
}
