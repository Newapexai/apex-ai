"use server";

import { z } from "zod";
import { cartItemsSchema, type Quote } from "@/lib/cart-types";
import { isRegion } from "@/lib/regions";
import { serviceClient } from "@/lib/supabase/service";

const input = z.object({
  items: cartItemsSchema,
  delivery: z.enum(["courier", "pickup"]).nullable(),
  region: z.string().refine(isRegion).nullable(),
  code: z.string().trim().max(32).nullable(),
});

/** Current prices, stock, discount and delivery for the cart in the browser. */
export async function quoteCart(raw: z.input<typeof input>): Promise<Quote | null> {
  const parsed = input.safeParse(raw);
  if (!parsed.success) return null;
  const { items, delivery, region, code } = parsed.data;
  const { data, error } = await serviceClient().rpc("quote_cart", {
    p_items: items.map((i) => ({ variant_id: i.variantId, quantity: i.quantity })),
    p_delivery: delivery ?? undefined,
    p_region: region ?? undefined,
    p_code: code ?? undefined,
  });
  if (error) {
    console.error("quote_cart", error.message);
    return null;
  }
  return data as Quote;
}
