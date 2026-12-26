import type { Metadata } from "next";
import { WishlistView } from "@/components/site/wishlist-view";
import { PageHead } from "@/components/ui/page-head";
import { getDictionary } from "@/i18n";
import type { Locale } from "@/i18n/config";
import { pageMeta } from "@/lib/seo";

export async function generateMetadata({ params }: PageProps<"/[locale]/wishlist">): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  return pageMeta(locale, "/wishlist", { title: getDictionary(locale).wishlist.title, index: false });
}

export default async function WishlistPage({ params }: PageProps<"/[locale]/wishlist">) {
  return <div className="shell"><PageHead title={getDictionary((await params).locale as Locale).wishlist.title} /><WishlistView /></div>;
}
