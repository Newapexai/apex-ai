import type { Metadata } from "next";
import { CartView } from "@/components/cart/cart-view";
import { PageHead } from "@/components/ui/page-head";
import { getDictionary } from "@/i18n";
import type { Locale } from "@/i18n/config";
import { regionOptions } from "@/lib/regions";
import { pageMeta } from "@/lib/seo";

export async function generateMetadata({ params }: PageProps<"/[locale]/cart">): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  return pageMeta(locale, "/cart", { title: getDictionary(locale).cart.title, index: false });
}

export default async function CartPage({ params }: PageProps<"/[locale]/cart">) {
  const locale = (await params).locale as Locale;
  return (
    <div className="shell">
      <PageHead title={getDictionary(locale).cart.title} />
      <CartView regions={regionOptions(locale)} />
    </div>
  );
}
