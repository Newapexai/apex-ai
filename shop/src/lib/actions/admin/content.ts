"use server";

import { refresh, updateTag } from "next/cache";
import { z } from "zod";
import { explain, failed, requireStaff, type Result, saved } from "@/lib/admin";
import { formI18n, optionalNumber } from "@/lib/form-data";
import { parseBnm, validIban } from "@/lib/money-data";
import { isRegion } from "@/lib/regions";
import { bankSchema, defaults, type Settings, settingSchemas } from "@/lib/settings-schema";
import type { Json } from "@/lib/supabase/database.types";

const text = (form: FormData, key: string) => String(form.get(key) ?? "").trim();
const on = (form: FormData, key: string) => form.get(key) === "on";
const empty = { ro: "", ru: "", en: "" };

async function saveSetting(key: string, value: object): Promise<Result> {
  const { db } = await requireStaff();
  // Row level security hides the row from staff who are not admins, so nothing would change without an error.
  const { data, error } = await db.from("store_settings").update({ value: value as { [key: string]: Json } }).eq("key", key).select("key");
  if (error) return explain(error);
  if (!data.length) return failed("Only an admin can change this.");
  updateTag("settings");
  refresh();
  return saved();
}

/* Home page, promotion, announcement ----------------------------------------- */
export async function saveHome(_: Result, form: FormData): Promise<Result> {
  const value = settingSchemas.home.safeParse({ title: formI18n(form, "title"), subtitle: formI18n(form, "subtitle"), image_url: text(form, "image_url"), cta_href: text(form, "cta_href") });
  return value.success ? saveSetting("home", value.data) : failed("Fill in the Romanian texts, a photo and a link such as /shop.");
}
export async function savePromo(_: Result, form: FormData): Promise<Result> {
  const active = on(form, "is_active");
  const title = formI18n(form, "title");
  const body = formI18n(form, "text");
  if (active && (!title || !body)) return failed("Write the Romanian title and text before switching the promotion on.");
  const value = settingSchemas.promo.safeParse({ is_active: active, title: title ?? defaults.promo.title, text: body ?? defaults.promo.text, code: text(form, "code").toUpperCase(), href: text(form, "href") || "/shop" });
  return value.success ? saveSetting("promo", value.data) : failed("The link must start with /, for example /shop?sale=1.");
}
export async function saveAnnouncement(_: Result, form: FormData): Promise<Result> {
  const active = on(form, "is_active");
  const body = formI18n(form, "text");
  if (active && !body) return failed("Write the Romanian text before switching it on.");
  return saveSetting("announcement", settingSchemas.announcement.parse({ is_active: active, text: body ?? defaults.announcement.text }));
}

/* Pages and questions ----------------------------------------------------------- */
export async function savePage(slug: string, _: Result, form: FormData): Promise<Result> {
  const { db } = await requireStaff();
  const title = formI18n(form, "title");
  const body = formI18n(form, "body");
  if (!title || !body) return failed("The Romanian title and text cannot be empty.");
  const { error } = await db.from("content_pages").update({ title, body }).eq("slug", slug);
  return error ? explain(error) : contentSaved();
}
export async function saveFaq(_: Result, form: FormData): Promise<Result> {
  const { db } = await requireStaff();
  const id = text(form, "id");
  const question = formI18n(form, "question");
  const answer = formI18n(form, "answer");
  if (!question || !answer) return failed("The Romanian question and answer cannot be empty.");
  const row = { question, answer, sort: Math.trunc(Number(text(form, "sort"))) || 0, is_active: on(form, "is_active") };
  const { error } = id ? await db.from("faq_items").update(row).eq("id", id) : await db.from("faq_items").insert(row);
  return error ? explain(error) : contentSaved();
}
export async function deleteFaq(id: string): Promise<Result> {
  const { db } = await requireStaff();
  const { error } = await db.from("faq_items").delete().eq("id", id);
  return error ? explain(error) : contentSaved();
}
function contentSaved(): Result {
  updateTag("content");
  refresh();
  return saved();
}

/* Settings (admins) -------------------------------------------------------------- */
async function current<K extends keyof Settings>(key: K): Promise<Settings[K]> {
  const { db } = await requireStaff();
  const { data } = await db.from("store_settings").select("value").eq("key", key).maybeSingle();
  const parsed = settingSchemas[key].safeParse(data?.value);
  return (parsed.success ? parsed.data : defaults[key]) as Settings[K];
}

export async function saveStore(_: Result, form: FormData): Promise<Result> {
  const fields = Object.fromEntries(["name", "legal_name", "idno", "email", "phone", "address", "pickup_address", "map_url", "facebook", "instagram", "telegram"].map((k) => [k, text(form, k)]));
  const value = settingSchemas.store.safeParse({ ...fields, hours: formI18n(form, "hours") ?? empty });
  if (value.success) return saveSetting("store", value.data);
  const field = String(value.error.issues[0].path[0]);
  return failed(field === "email" ? "The e-mail address is not valid." : field === "name" ? "The shop needs a name." : "Links must start with https://.");
}

export async function savePayments(_: Result, form: FormData): Promise<Result> {
  const max = optionalNumber.safeParse(text(form, "cod_max_mdl"));
  if (!max.success) return failed("The limit for cash must be a number.");
  const value = {
    ...(await current("commerce")), cod_enabled: on(form, "cod_enabled"), cod_max_mdl: max.data || null, pickup_enabled: on(form, "pickup_enabled"),
    bank_transfer_enabled: on(form, "bank_transfer_enabled"), maib_enabled: on(form, "maib_enabled"),
  };
  return saveSetting("commerce", value);
}
export async function saveBank(_: Result, form: FormData): Promise<Result> {
  const iban = text(form, "iban").replace(/\s/g, "").toUpperCase();
  if (iban && !validIban(iban)) return failed("This IBAN has a typing mistake. Check it against your contract.");
  const value = bankSchema.safeParse({ beneficiary: text(form, "beneficiary"), iban, bank: text(form, "bank"), bic: text(form, "bic").toUpperCase() });
  return value.success ? saveSetting("bank", value.data) : failed("One of the fields is too long.");
}
export async function saveRate(_: Result, form: FormData): Promise<Result> {
  const rate = optionalNumber.safeParse(text(form, "eur_rate"));
  if (!rate.success || !rate.data || rate.data < 1 || rate.data > 100) return failed("Enter how many lei one euro costs, for example 19.90.");
  return saveSetting("commerce", { ...(await current("commerce")), eur_rate: rate.data, eur_rate_date: new Date().toISOString().slice(0, 10) });
}
/** Today's official rate from the National Bank of Moldova. */
export async function fetchRate(): Promise<Result> {
  await requireStaff();
  const today = new Intl.DateTimeFormat("ro-MD", { timeZone: "Europe/Chisinau", day: "2-digit", month: "2-digit", year: "numeric" }).format(new Date());
  try {
    const response = await fetch(`https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=${today}`, { signal: AbortSignal.timeout(8000), cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const rate = parseBnm(await response.text());
    if (!rate) throw new Error("no EUR in the answer");
    return saveSetting("commerce", { ...(await current("commerce")), eur_rate: rate, eur_rate_date: new Date().toISOString().slice(0, 10) });
  } catch (error) {
    console.error("BNM:", error instanceof Error ? error.message : error);
    return failed("The National Bank did not answer. Enter the rate by hand.");
  }
}

const zone = z.object({
  id: z.uuid().or(z.literal("")), base_price: optionalNumber, included_kg: optionalNumber, price_per_extra_kg: optionalNumber, free_over: optionalNumber, eta_min_days: optionalNumber, eta_max_days: optionalNumber, sort: optionalNumber,
});
export async function saveZone(_: Result, form: FormData): Promise<Result> {
  const { db } = await requireStaff();
  const input = zone.safeParse(Object.fromEntries(form));
  const name = formI18n(form, "name");
  const regions = form.getAll("regions").map(String).filter(isRegion);
  if (!input.success || !name) return failed("Fill in the Romanian name, and numbers without letters.");
  const v = input.data;
  if (!regions.length) return failed("Choose at least one district.");
  // One district in two zones would make the price depend on their order.
  const { data: others } = await db.from("shipping_zones").select("id, name, regions").eq("is_active", true);
  const clash = others?.find((o) => o.id !== v.id && o.regions.some((r) => regions.includes(r)));
  if (clash && on(form, "is_active")) return failed(`A chosen district already belongs to “${(clash.name as { en?: string; ro: string }).en ?? (clash.name as { ro: string }).ro}”.`);
  const row = {
    name, regions, base_price: v.base_price ?? 0, included_kg: v.included_kg ?? 0, price_per_extra_kg: v.price_per_extra_kg ?? 0, free_over: v.free_over || null,
    eta_min_days: v.eta_min_days ?? 1, eta_max_days: v.eta_max_days ?? 3, sort: v.sort ?? 0, cod_allowed: on(form, "cod_allowed"), is_active: on(form, "is_active"),
  };
  if (row.eta_max_days < row.eta_min_days) return failed("The longest time cannot be shorter than the shortest.");
  const { error } = v.id ? await db.from("shipping_zones").update(row).eq("id", v.id) : await db.from("shipping_zones").insert(row);
  if (error) return explain(error);
  updateTag("settings");
  refresh();
  return saved();
}
export async function deleteZone(id: string): Promise<Result> {
  const { db } = await requireStaff();
  const { error } = await db.from("shipping_zones").delete().eq("id", id);
  if (error) return explain(error);
  updateTag("settings");
  refresh();
  return saved();
}

export async function removeDemo(_: Result, form: FormData): Promise<Result> {
  const { db } = await requireStaff();
  if (text(form, "confirm").toUpperCase() !== "REMOVE") return failed("Type REMOVE to confirm.");
  const { error } = await db.rpc("remove_demo_data");
  if (error) return explain(error);
  updateTag("catalog");
  updateTag("settings");
  updateTag("reviews");
  refresh();
  return saved();
}
export async function saveDemoMode(_: Result, form: FormData): Promise<Result> {
  return saveSetting("commerce", { ...(await current("commerce")), demo_mode: on(form, "demo_mode"), demo_checkout: on(form, "demo_checkout") });
}
