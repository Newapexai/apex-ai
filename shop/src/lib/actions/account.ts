"use server";

import { redirect } from "next/navigation";
import { refresh, updateTag } from "next/cache";
import { z } from "zod";
import { locales, type Locale } from "@/i18n/config";
import { isRegion } from "@/lib/regions";
import { getUser } from "@/lib/session";
import { sessionClient } from "@/lib/supabase/server";

export type FormState = { ok?: true; error?: "invalid" | "not_allowed" | "server"; at?: number };
const done = (): FormState => ({ ok: true, at: Date.now() });
const phone = z.string().trim().max(32).regex(/^\+?[\d\s().-]{6,}$/);

export async function updateProfile(_: FormState, form: FormData): Promise<FormState> {
  const input = z.object({ full_name: z.string().trim().min(2).max(120), phone: phone.or(z.literal("")), locale: z.enum(locales) }).safeParse(Object.fromEntries(form));
  const user = await getUser();
  if (!input.success || !user) return { error: "invalid" };
  const { error } = await (await sessionClient()).from("profiles").update(input.data).eq("id", user.id);
  if (error) return { error: "server" };
  refresh();
  return done();
}

export async function saveAddress(_: FormState, form: FormData): Promise<FormState> {
  const input = z
    .object({
      id: z.uuid().or(z.literal("")), full_name: z.string().trim().min(2).max(120), phone, region: z.string().refine(isRegion), city: z.string().trim().min(2).max(120),
      street: z.string().trim().min(3).max(200), postal_code: z.string().trim().max(12), is_default: z.literal("on").optional(),
    })
    .safeParse(Object.fromEntries(form));
  const user = await getUser();
  if (!input.success || !user) return { error: "invalid" };
  const { id, is_default, ...address } = input.data;
  const db = await sessionClient();
  const { count } = await db.from("addresses").select("id", { count: "exact", head: true }).eq("user_id", user.id);
  if (!id && (count ?? 0) >= 20) return { error: "not_allowed" };
  const makeDefault = is_default === "on" || count === 0;
  if (makeDefault) await db.from("addresses").update({ is_default: false }).eq("user_id", user.id);
  const row = { ...address, is_default: makeDefault };
  const { error } = id ? await db.from("addresses").update(row).eq("id", id).eq("user_id", user.id) : await db.from("addresses").insert(row);
  if (error) return { error: "server" };
  refresh();
  return done();
}

export async function deleteAddress(id: string): Promise<void> {
  const user = await getUser();
  if (user && z.uuid().safeParse(id).success) await (await sessionClient()).from("addresses").delete().eq("id", id).eq("user_id", user.id);
  refresh();
}

export async function submitReview(productId: string, _: FormState, form: FormData): Promise<FormState> {
  const input = z.object({ rating: z.coerce.number().int().min(1).max(5), title: z.string().trim().max(120), body: z.string().trim().min(10).max(4000) }).safeParse(Object.fromEntries(form));
  if (!input.success || !z.uuid().safeParse(productId).success || !(await getUser())) return { error: "invalid" };
  // The database allows this only for a delivered order that holds the product.
  const { error } = await (await sessionClient()).from("reviews").insert({ product_id: productId, ...input.data });
  if (error) return { error: error.code === "42501" || error.code === "23505" ? "not_allowed" : "server" };
  refresh();
  return done();
}

export async function cancelOrder(orderId: string, token: string, locale: Locale): Promise<void> {
  if (z.uuid().safeParse(orderId).success) {
    const { error } = await (await sessionClient()).rpc("cancel_my_order", { p_order: orderId });
    if (!error) updateTag("catalog");
  }
  redirect(`/${locale}/order/${/^[0-9a-f]{48}$/.test(token) ? token : ""}`);
}
