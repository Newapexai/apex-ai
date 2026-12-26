"use server";

import { refresh, updateTag } from "next/cache";
import { redirect } from "next/navigation";
import { z } from "zod";
import { explain, failed, requireStaff, type Result, saved } from "@/lib/admin";
import { formI18n, optionalNumber } from "@/lib/form-data";
import { Constants, type Json } from "@/lib/supabase/database.types";

const E = Constants.public.Enums;
const text = z.string().trim();
const emptyToNull = (value: string) => value || null;
const https = text.refine((v) => !v || /^https:\/\/\S+$/.test(v), "Links to sources must start with https://").transform(emptyToNull);
const file = text.regex(/^(\/(?!\/)|https:\/\/|http:\/\/(127\.0\.0\.1|localhost))/, "A picture or video has no valid address.");
const triple = z.object({ ro: text, ru: text, en: text });
const orNull = (t: z.infer<typeof triple>) => (t.ro ? { ro: t.ro, ...(t.ru && { ru: t.ru }), ...(t.en && { en: t.en }) } : null);
const choice = <T extends readonly [string, ...string[]]>(values: T) => z.enum(values).or(z.literal("")).transform((v) => v || null);
const yesNo = z.enum(["", "yes", "no"]).transform((v) => (v === "" ? null : v === "yes"));
const on = z.literal("on").optional().transform((v) => v === "on");

/** Lists edited in the browser arrive as JSON. */
const list = <T extends z.ZodType>(item: T, max: number) =>
  z.string().transform((value, ctx) => { try { return JSON.parse(value) as unknown; } catch { ctx.addIssue({ code: "custom", message: "The form was not sent completely." }); return z.NEVER; } }).pipe(z.array(item).max(max));

const input = z.object({
  id: z.uuid().or(z.literal("")).transform(emptyToNull),
  slug: text.toLowerCase().regex(/^[a-z0-9]+(-[a-z0-9]+)*$/, "The web address may hold small letters, digits and hyphens."),
  brand_id: z.uuid().or(z.literal("")).transform(emptyToNull),
  category_id: z.uuid("Choose a category."),
  status: z.enum(E.product_status),
  price: optionalNumber.refine((n): n is number => n !== null && n > 0, "Enter a price above zero."),
  compare_at_price: optionalNumber,
  is_featured: on, is_staff_pick: on, is_demo: on,
  warranty_months: optionalNumber, shipping_weight_kg: optionalNumber, spec_source_url: https.optional().default(null),
  extra_specs: list(z.object({ label: triple, value: triple }), 40),
  variants: list(z.object({
    id: z.uuid().nullable(), sku: text.min(2, "Every version needs an SKU of at least 2 characters.").max(64), title: triple, image_url: text, price: z.string().pipe(optionalNumber),
    stock: z.string().pipe(optionalNumber), low_stock_threshold: z.string().pipe(optionalNumber), is_active: z.boolean(),
  }), 60),
  media: list(z.object({ type: z.enum(E.media_type), url: file, poster_url: text, alt: triple, fit: z.enum(["contain", "cover"]), source_url: https }), 40),
  fits_vehicles: list(z.uuid(), 300).optional(),
  fits_kinds: list(z.enum(["scooter", "ebike", "dirtbike"]), 3).optional(),
});
const specs = z.object({
  motor_layout: choice(E.motor_layout), suspension: choice(E.suspension_kind), water_rating: text.max(12).transform(emptyToNull), is_foldable: yesNo, removable_battery: yesNo,
  ...Object.fromEntries(["motor_power_w", "peak_power_w", "battery_v", "battery_ah", "battery_wh", "range_km", "top_speed_kmh", "charge_time_h", "tire_size_in", "weight_kg", "max_load_kg"].map((k) => [k, optionalNumber])),
});

export async function saveProduct(_: Result, form: FormData): Promise<Result> {
  const { db } = await requireStaff();
  const values = Object.fromEntries(form);
  const parsed = input.safeParse(values);
  if (!parsed.success) return failed(parsed.error.issues[0].message.startsWith("Invalid") ? "Check the numbers: they cannot be negative or contain letters." : parsed.error.issues[0].message);
  const name = formI18n(form, "name");
  if (!name) return failed("The Romanian name is missing.");
  const p = parsed.data;
  if (p.compare_at_price !== null && p.compare_at_price <= p.price) return failed("The earlier price must be higher than the price now.");
  if (!p.variants.length) return failed("Add at least one version with an SKU.");
  if (p.status === "active" && !p.media.some((m) => m.type === "image")) return failed("Add a photo before the product goes on sale, or save it as a draft.");

  const isVehicle = form.has("motor_layout");
  const vehicle = isVehicle ? specs.safeParse(values) : null;
  if (vehicle && !vehicle.success) return failed("Check the specifications: numbers cannot be negative or contain letters.");
  const payload = {
    ...p, name, summary: formI18n(form, "summary"), description: formI18n(form, "description"), ...vehicle?.data,
    brakes: isVehicle ? z.array(z.enum(E.brake_kind)).catch([]).parse(form.getAll("brakes")) : [],
    extra_specs: p.extra_specs.flatMap((s) => { const label = orNull(s.label); const value = orNull(s.value); return label && value ? [{ label, value }] : []; }),
    variants: p.variants.map((v) => ({ ...v, title: orNull(v.title), image_url: v.image_url || null, low_stock_threshold: v.low_stock_threshold ?? 2 })),
    media: p.media.map((m) => ({ ...m, alt: orNull(m.alt), poster_url: m.poster_url || null })),
    fits_vehicles: isVehicle ? [] : (p.fits_vehicles ?? []), fits_kinds: isVehicle ? [] : (p.fits_kinds ?? []),
  };
  const { data: id, error } = await db.rpc("save_product", { p: payload as unknown as Json });
  if (error) return explain(error);
  updateTag("catalog");
  if (!p.id) redirect(`/admin/products/${id}?created=1`);
  refresh();
  return saved();
}

export async function deleteProduct(id: string): Promise<Result> {
  const { db } = await requireStaff();
  const { error } = await db.from("products").delete().eq("id", id);
  if (error) return explain(error);
  updateTag("catalog");
  redirect("/admin/products");
}
