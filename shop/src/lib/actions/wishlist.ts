"use server";

import { cookies } from "next/headers";
import { z } from "zod";
import { SIGNED_IN } from "@/lib/supabase/cookies";
import { sessionClient } from "@/lib/supabase/server";

/** Merges this device's list into the account and returns the result; null when nobody is signed in. */
export async function mergeWishlist(raw: string[]): Promise<string[] | null> {
  const ids = z.array(z.uuid()).max(200).safeParse(raw);
  const db = await sessionClient();
  const { data: auth } = await db.auth.getClaims();
  if (!auth) {
    (await cookies()).delete(SIGNED_IN);
    return null;
  }
  if (ids.success && ids.data.length) {
    // Products may have been removed since; one stale id must not block the others.
    const { data: known } = await db.from("products").select("id").in("id", ids.data);
    if (known?.length) await db.from("wishlist_items").upsert(known.map((p) => ({ product_id: p.id })), { ignoreDuplicates: true });
  }
  const { data } = await db.from("wishlist_items").select("product_id").order("created_at", { ascending: false });
  return data?.map((row) => row.product_id) ?? null;
}

export async function saveWish(productId: string, on: boolean): Promise<void> {
  if (!z.uuid().safeParse(productId).success) return;
  const db = await sessionClient();
  const { data: auth } = await db.auth.getClaims();
  if (!auth) return;
  if (on) await db.from("wishlist_items").upsert({ product_id: productId }, { ignoreDuplicates: true });
  else await db.from("wishlist_items").delete().eq("product_id", productId).eq("user_id", auth.claims.sub);
}
