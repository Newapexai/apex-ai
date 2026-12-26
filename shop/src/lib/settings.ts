import "server-only";
import { cacheLife, cacheTag } from "next/cache";
import { z } from "zod";
import type { I18nText } from "@/i18n/config";
import type { Zone } from "./shipping";
import { isConfigured } from "./supabase/env";
import { publicClient } from "./supabase/public";
import { bankSchema, defaults, settingSchemas, type Settings } from "./settings-schema";
import { serviceClient } from "./supabase/service";

export async function getSettings(): Promise<Settings> {
  "use cache";
  cacheTag("settings");
  cacheLife({ stale: 300, revalidate: 600, expire: 86400 });
  if (!isConfigured) return defaults;
  const { data, error } = await publicClient().from("store_settings").select("key, value");
  if (error) throw new Error(`Settings query failed: ${error.message}`);
  const values = Object.fromEntries(data.map((row) => [row.key, row.value]));
  // A damaged entry falls back to its default instead of taking the site down.
  const read = <K extends keyof Settings>(key: K) => {
    const result = settingSchemas[key].safeParse(values[key]);
    return (result.success ? result.data : defaults[key]) as Settings[K];
  };
  return { store: read("store"), commerce: read("commerce"), home: read("home"), promo: read("promo"), announcement: read("announcement") };
}

/** Bank details are shown only on orders paid by transfer, so they are not public. */
export async function getBankDetails(): Promise<z.infer<typeof bankSchema> | null> {
  const { data } = await serviceClient().from("store_settings").select("value").eq("key", "bank").maybeSingle();
  const bank = bankSchema.safeParse(data?.value);
  return bank.success && bank.data.iban ? bank.data : null;
}

export async function getZones(): Promise<Zone[]> {
  "use cache";
  cacheTag("settings");
  cacheLife({ stale: 300, revalidate: 600, expire: 86400 });
  if (!isConfigured) return [];
  const { data, error } = await publicClient().from("shipping_zones").select("*").eq("is_active", true).order("sort");
  if (error) throw new Error(`Zones query failed: ${error.message}`);
  return data.map((z) => ({
    id: z.id, name: z.name as I18nText, regions: z.regions, basePrice: Number(z.base_price), includedKg: Number(z.included_kg),
    pricePerExtraKg: Number(z.price_per_extra_kg), freeOver: z.free_over === null ? null : Number(z.free_over),
    etaMin: z.eta_min_days, etaMax: z.eta_max_days, codAllowed: z.cod_allowed,
  }));
}

export type ContentPage = { slug: string; title: I18nText; body: I18nText; updatedAt: string };

export async function getPage(slug: string): Promise<ContentPage | null> {
  "use cache";
  cacheTag("content");
  cacheLife("days");
  if (!isConfigured) return null;
  const { data, error } = await publicClient().from("content_pages").select("*").eq("slug", slug).maybeSingle();
  if (error) throw new Error(`Page query failed: ${error.message}`);
  return data && { slug: data.slug, title: data.title as I18nText, body: data.body as I18nText, updatedAt: data.updated_at };
}

export async function getFaq(): Promise<{ id: string; question: I18nText; answer: I18nText }[]> {
  "use cache";
  cacheTag("content");
  cacheLife("days");
  if (!isConfigured) return [];
  const { data, error } = await publicClient().from("faq_items").select("id, question, answer").eq("is_active", true).order("sort");
  if (error) throw new Error(`FAQ query failed: ${error.message}`);
  return data.map((f) => ({ id: f.id, question: f.question as I18nText, answer: f.answer as I18nText }));
}
