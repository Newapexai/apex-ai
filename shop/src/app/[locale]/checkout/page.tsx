import type { Metadata } from "next";
import { Suspense } from "react";
import { CheckoutForm } from "@/components/cart/checkout-form";
import { PageHead } from "@/components/ui/page-head";
import { getDictionary } from "@/i18n";
import type { Locale } from "@/i18n/config";
import { maibReady } from "@/lib/payments/maib";
import { regionOptions } from "@/lib/regions";
import { pageMeta } from "@/lib/seo";
import { getUser } from "@/lib/session";
import { getSettings } from "@/lib/settings";
import { sessionClient } from "@/lib/supabase/server";

export async function generateMetadata({ params }: PageProps<"/[locale]/checkout">): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  return pageMeta(locale, "/checkout", { title: getDictionary(locale).checkout.title, index: false });
}

export default async function CheckoutPage({ params }: PageProps<"/[locale]/checkout">) {
  const locale = (await params).locale as Locale;
  return (
    <div className="shell">
      <PageHead title={getDictionary(locale).checkout.title} />
      <Suspense fallback={<div aria-hidden className="h-[40rem] border-t border-line" />}><Checkout locale={locale} /></Suspense>
    </div>
  );
}

async function Checkout({ locale }: { locale: Locale }) {
  const [user, { store, commerce }] = await Promise.all([getUser(), getSettings()]);
  let customer = null;
  if (user) {
    const db = await sessionClient();
    const [{ data: profile }, { data: addresses }] = await Promise.all([
      db.from("profiles").select("full_name, phone").eq("id", user.id).maybeSingle(),
      db.from("addresses").select("id, full_name, phone, region, city, street, postal_code, is_default").eq("user_id", user.id).order("created_at"),
    ]);
    customer = { email: user.email, name: profile?.full_name ?? "", phone: profile?.phone ?? "", addresses: addresses ?? [] };
  }
  return <CheckoutForm key={user?.id ?? "guest"} regions={regionOptions(locale)} commerce={commerce} pickupAddress={store.pickup_address} maibReady={maibReady} customer={customer} />;
}
