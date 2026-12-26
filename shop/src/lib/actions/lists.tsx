"use server";

import { z } from "zod";
import { ProductCard } from "@/components/product/card";
import { isLocale } from "@/i18n/config";
import { getCatalog } from "@/lib/catalog/queries";
import { getSettings } from "@/lib/settings";

/** The cards of a wishlist, rendered on the server. Products no longer sold are left out. */
export async function wishlistCards(productIds: string[], locale: string): Promise<{ id: string; card: React.ReactNode }[]> {
  const ids = z.array(z.uuid()).max(200).safeParse(productIds);
  if (!ids.success || !isLocale(locale)) return [];
  const [{ products }, { commerce }] = await Promise.all([getCatalog(), getSettings()]);
  return ids.data.flatMap((id) => {
    const product = products.find((p) => p.id === id);
    return product ? [{ id, card: <ProductCard product={product} locale={locale} rate={commerce.eur_rate} /> }] : [];
  });
}
