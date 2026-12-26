"use server";

import { z } from "zod";
import { ProductRow } from "@/components/product/card";
import { isLocale } from "@/i18n/config";
import { getCatalog } from "@/lib/catalog/queries";
import { goesWith } from "@/lib/catalog/related";
import { getSettings } from "@/lib/settings";

/** Product cards for what fits the cart, rendered on the server; null when there is nothing to suggest. */
export async function cartSuggestions(productIds: string[], locale: string) {
  const ids = z.array(z.uuid()).max(50).safeParse(productIds);
  if (!ids.success || !isLocale(locale)) return null;
  const products = goesWith(await getCatalog(), ids.data);
  return products.length ? <ProductRow products={products} locale={locale} rate={(await getSettings()).commerce.eur_rate} /> : null;
}
