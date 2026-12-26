"use server";

import { refresh, updateTag } from "next/cache";
import { z } from "zod";
import { explain, failed, requireStaff, type Result, saved } from "@/lib/admin";
import { formI18n, optionalNumber } from "@/lib/form-data";
import { Constants } from "@/lib/supabase/database.types";

const uuid = z.uuid();
const slug = z.string().trim().toLowerCase().regex(/^[a-z0-9]+(-[a-z0-9]+)*$/);

/* Stock ------------------------------------------------------------------ */
export async function adjustStock(variantId: string, _: Result, form: FormData): Promise<Result> {
  const { db } = await requireStaff();
  const input = z.object({ delta: z.coerce.number().int().min(-100_000).max(100_000).refine((n) => n !== 0), reason: z.string().trim().min(1).max(200) }).safeParse(Object.fromEntries(form));
  if (!input.success) return failed("Enter how many came in (5) or went out (-2), and why.");
  const { error } = await db.rpc("adjust_stock", { p_variant: variantId, p_delta: input.data.delta, p_reason: input.data.reason });
  if (error) return explain(error);
  updateTag("catalog");
  refresh();
  return saved();
}

/* Categories and brands --------------------------------------------------- */
export async function saveCategory(_: Result, form: FormData): Promise<Result> {
  const { db } = await requireStaff();
  const input = z.object({
    id: uuid.or(z.literal("")), slug, kind: z.enum(Constants.public.Enums.product_kind), image_url: z.string().trim().max(500), sort: z.coerce.number().int(), is_active: z.literal("on").optional(),
  }).safeParse(Object.fromEntries(form));
  const name = formI18n(form, "name");
  if (!input.success || !name) return failed("A category needs a Romanian name and a web address of small letters, digits and hyphens.");
  const { id, is_active, image_url, ...rest } = input.data;
  const row = { ...rest, name, description: formI18n(form, "description"), image_url: image_url || null, is_active: is_active === "on" };
  const { error } = id ? await db.from("categories").update(row).eq("id", id) : await db.from("categories").insert(row);
  return error ? explain(error) : catalogSaved();
}
export async function deleteCategory(id: string): Promise<Result> {
  const { db } = await requireStaff();
  const { error } = await db.from("categories").delete().eq("id", id);
  return error ? (error.code === "23503" ? failed("Move or delete its products first.") : explain(error)) : catalogSaved();
}
export async function saveBrand(_: Result, form: FormData): Promise<Result> {
  const { db } = await requireStaff();
  const input = z.object({ id: uuid.or(z.literal("")), slug, name: z.string().trim().min(1).max(80), sort: z.coerce.number().int() }).safeParse(Object.fromEntries(form));
  if (!input.success) return failed("A brand needs a name and a web address of small letters, digits and hyphens.");
  const { id, ...row } = input.data;
  const { error } = id ? await db.from("brands").update(row).eq("id", id) : await db.from("brands").insert(row);
  return error ? explain(error) : catalogSaved();
}
export async function deleteBrand(id: string): Promise<Result> {
  const { db } = await requireStaff();
  const { error } = await db.from("brands").delete().eq("id", id);
  return error ? explain(error) : catalogSaved();
}
function catalogSaved(): Result {
  updateTag("catalog");
  refresh();
  return saved();
}

/* Discounts ---------------------------------------------------------------- */
/** The form's date and time are Moldovan; the database stores moments. */
function moldovaTime(value: string): string | null {
  if (!value) return null;
  const utc = new Date(`${value}:00Z`);
  if (Number.isNaN(utc.getTime())) return null;
  const shown = new Date(`${new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Chisinau", dateStyle: "short", timeStyle: "medium" }).format(utc).replace(" ", "T")}Z`);
  return new Date(utc.getTime() - (shown.getTime() - utc.getTime())).toISOString();
}
export async function saveDiscount(_: Result, form: FormData): Promise<Result> {
  const { db } = await requireStaff();
  const input = z.object({
    id: uuid.or(z.literal("")), code: z.string().trim().toUpperCase().regex(/^[A-Z0-9_-]{3,32}$/), description: z.string().trim().max(200), type: z.enum(Constants.public.Enums.discount_type),
    value: optionalNumber, min_subtotal: optionalNumber, category_id: uuid.or(z.literal("")), starts_at: z.string(), ends_at: z.string(), usage_limit: optionalNumber, per_customer_limit: optionalNumber, is_active: z.literal("on").optional(),
  }).safeParse(Object.fromEntries(form));
  if (!input.success) return failed("The code needs 3 to 32 letters, digits, hyphens or underscores.");
  const v = input.data;
  if (v.type !== "free_shipping" && !v.value) return failed("Enter how much the code takes off.");
  if (v.type === "percent" && v.value! > 100) return failed("A percentage cannot be above 100.");
  const row = {
    code: v.code, description: v.description, type: v.type, value: v.type === "free_shipping" ? 0 : v.value!, min_subtotal: v.min_subtotal ?? 0, category_id: v.category_id || null,
    starts_at: moldovaTime(v.starts_at), ends_at: moldovaTime(v.ends_at), usage_limit: v.usage_limit, per_customer_limit: v.per_customer_limit, is_active: v.is_active === "on",
  };
  if (row.starts_at && row.ends_at && row.ends_at <= row.starts_at) return failed("The end must come after the start.");
  const { error } = v.id ? await db.from("discounts").update(row).eq("id", v.id) : await db.from("discounts").insert(row);
  if (error) return explain(error);
  refresh();
  return saved();
}
export async function deleteDiscount(id: string): Promise<Result> {
  const { db } = await requireStaff();
  const { error } = await db.from("discounts").delete().eq("id", id);
  if (error) return explain(error);
  refresh();
  return saved();
}

/* Reviews and messages ------------------------------------------------------ */
export async function moderateReview(id: string, _: Result, form: FormData): Promise<Result> {
  const { db } = await requireStaff();
  const input = z.object({ status: z.enum(["approved", "rejected"]), admin_reply: z.string().trim().max(2000) }).safeParse(Object.fromEntries(form));
  if (!input.success) return failed("The answer is too long.");
  const { error } = await db.from("reviews").update(input.data).eq("id", id);
  if (error) return explain(error);
  updateTag("reviews");
  updateTag("catalog");
  refresh();
  return saved();
}
export async function handleMessage(id: string, handled: boolean): Promise<Result> {
  const { db } = await requireStaff();
  const { error } = await db.from("contact_messages").update({ is_handled: handled }).eq("id", id);
  if (error) return explain(error);
  refresh();
  return saved();
}
export async function deleteMessage(id: string): Promise<Result> {
  const { db } = await requireStaff();
  const { error } = await db.from("contact_messages").delete().eq("id", id);
  if (error) return explain(error);
  refresh();
  return saved();
}

/* Customers ------------------------------------------------------------------ */
export async function setRole(userId: string, _: Result, form: FormData): Promise<Result> {
  const { db } = await requireStaff();
  const role = z.enum(Constants.public.Enums.app_role).safeParse(form.get("role"));
  if (!role.success) return failed("Choose a role.");
  const { error } = await db.rpc("set_user_role", { p_user: userId, p_role: role.data });
  if (error) return explain(error);
  refresh();
  return saved();
}
