import type { NextRequest } from "next/server";
import { z } from "zod";
import { getDictionary } from "@/i18n";
import { locales, pick } from "@/i18n/config";
import { answer } from "@/lib/assistant/engine";
import { rephrase } from "@/lib/assistant/llm";
import { getCatalog } from "@/lib/catalog/queries";
import { formatMoney } from "@/lib/format";
import { maibReady } from "@/lib/payments/maib";
import { withinLimit } from "@/lib/request";
import { getSettings, getZones } from "@/lib/settings";

const flag = z.boolean().optional();
const amount = z.number().min(0).max(10_000_000).optional();
const body = z.object({
  locale: z.enum(locales),
  currency: z.enum(["MDL", "EUR"]).default("MDL"),
  message: z.string().trim().min(1).max(400),
  state: z.object({
    need: z.object({
      kind: z.enum(["scooter", "ebike", "dirtbike", "accessory", "part"]).optional(), brands: z.array(z.string().max(60)).max(10).optional(),
      minPrice: amount, maxPrice: amount, daily: amount, maxWeight: amount, load: amount, speed: amount, power: amount,
      foldable: flag, removable: flag, suspension: flag, dual: flag, water: flag, stock: flag, sort: z.enum(["price", "weight", "power", "range", "speed"]).optional(),
    }),
    shown: z.array(z.string().max(120)).max(4),
  }).default({ need: {}, shown: [] }),
});

export type AssistantProduct = { slug: string; name: string; price: number; from: boolean; image: string | null; inStock: boolean };

export async function POST(request: NextRequest) {
  const parsed = body.safeParse(await request.json().catch(() => null));
  if (!parsed.success) return Response.json({ error: "invalid" }, { status: 400 });
  if (!(await withinLimit("assistant", 40, 600))) return Response.json({ error: "rate_limited" }, { status: 429 });

  const { locale, currency, message, state } = parsed.data;
  const [catalog, zones, settings] = await Promise.all([getCatalog(), getZones(), getSettings()]);
  const draft = answer(message, state, {
    catalog, zones, settings, maibReady, locale, t: getDictionary(locale), money: (mdl) => formatMoney(mdl, currency, settings.commerce.eur_rate, locale),
  });
  const wording = await rephrase(message, draft, catalog, locale);
  const products: AssistantProduct[] = draft.slugs.flatMap((slug) => catalog.products.find((p) => p.slug === slug) ?? []).map((p) => ({
    slug: p.slug, name: pick(p.name, locale), price: p.price, from: p.hasPriceRange, image: p.media.find((m) => m.type === "image")?.url ?? null, inStock: p.stock > 0,
  }));
  return Response.json({ text: wording ?? draft.text, products, links: draft.links, suggestions: draft.suggestions, state: draft.state });
}
