import "server-only";
import { cacheLife, cacheTag } from "next/cache";
import type { I18nText } from "@/i18n/config";
import { isConfigured } from "@/lib/supabase/env";
import { publicClient } from "@/lib/supabase/public";
import type { Catalog, Product, Variant } from "./types";

/**
 * The whole published catalogue in one cached object. Filtering, search and recommendations run in memory on top of it,
 * which is fast and free up to roughly a thousand products.
 */
export async function getCatalog(): Promise<Catalog> {
  "use cache";
  cacheTag("catalog");
  cacheLife({ stale: 300, revalidate: 300, expire: 86400 });
  if (!isConfigured) return { products: [], categories: [], brands: [], fits: [] };

  const db = publicClient();
  const [categories, brands, products, fits] = await Promise.all([
    db.from("categories").select("id, slug, kind, name, description, image_url").eq("is_active", true).order("sort"),
    db.from("brands").select("id, slug, name").order("sort"),
    db
      .from("products")
      .select("*, product_variants (id, sku, title, image_url, price, stock, low_stock_threshold, is_active, sort), product_media (type, url, poster_url, alt, fit, sort, id)")
      .eq("status", "active")
      .order("created_at", { ascending: false })
      .order("slug"),
    db.from("compatibility").select("accessory_id, vehicle_id, vehicle_kind"),
  ]);
  const error = categories.error ?? brands.error ?? products.error ?? fits.error;
  if (error) throw new Error(`Catalogue query failed: ${error.message}`);

  const categoryById = new Map(categories.data!.map((c) => [c.id, c]));
  const brandById = new Map(brands.data!.map((b) => [b.id, b]));

  const list: Product[] = [];
  for (const row of products.data!) {
    const category = categoryById.get(row.category_id);
    if (!category) continue;
    const variants: Variant[] = row.product_variants
      .filter((v) => v.is_active)
      .sort((a, b) => a.sort - b.sort)
      .map((v) => ({
        id: v.id, sku: v.sku, title: v.title as I18nText | null, imageUrl: v.image_url,
        price: Number(v.price ?? row.price), stock: v.stock, low: v.low_stock_threshold,
      }));
    if (variants.length === 0) continue;
    const prices = variants.map((v) => v.price);
    const price = Math.min(...prices);
    const number = (value: number | null) => (value === null ? null : Number(value));
    list.push({
      id: row.id,
      slug: row.slug,
      name: row.name as I18nText,
      summary: row.summary as I18nText | null,
      description: row.description as I18nText | null,
      kind: category.kind,
      category: { slug: category.slug, name: category.name as I18nText },
      brand: row.brand_id ? (brandById.get(row.brand_id) ?? null) : null,
      price,
      hasPriceRange: Math.max(...prices) > price,
      compareAt: row.compare_at_price !== null && Number(row.compare_at_price) > price ? Number(row.compare_at_price) : null,
      specs: {
        motorLayout: row.motor_layout, motorPower: row.motor_power_w, peakPower: row.peak_power_w,
        batteryV: number(row.battery_v), batteryAh: number(row.battery_ah), batteryWh: row.battery_wh,
        range: row.range_km, speed: row.top_speed_kmh, charge: number(row.charge_time_h), suspension: row.suspension,
        brakes: row.brakes, tire: number(row.tire_size_in), weight: number(row.weight_kg), maxLoad: row.max_load_kg,
        water: row.water_rating, foldable: row.is_foldable, removable: row.removable_battery,
      },
      extraSpecs: row.extra_specs as Product["extraSpecs"],
      warrantyMonths: row.warranty_months,
      shippingWeight: Number(row.shipping_weight_kg ?? row.weight_kg ?? 1),
      variants,
      media: row.product_media
        .sort((a, b) => a.sort - b.sort || a.id.localeCompare(b.id))
        .map((m) => ({ type: m.type, url: m.url, poster: m.poster_url, alt: m.alt as I18nText | null, fit: m.fit === "cover" ? "cover" : "contain" })),
      stock: variants.reduce((sum, v) => sum + v.stock, 0),
      isFeatured: row.is_featured,
      isStaffPick: row.is_staff_pick,
      isDemo: row.is_demo,
      rating: row.rating_count > 0 ? Number(row.rating_avg) : null,
      ratingCount: row.rating_count,
      createdAt: row.created_at,
      updatedAt: row.updated_at,
    });
  }

  return {
    products: list,
    categories: categories.data!.map((c) => ({
      id: c.id, slug: c.slug, kind: c.kind, name: c.name as I18nText, description: c.description as I18nText | null, imageUrl: c.image_url,
    })),
    brands: brands.data!.filter((b) => list.some((p) => p.brand?.id === b.id)),
    fits: fits.data!.map((f) => ({ accessoryId: f.accessory_id, vehicleId: f.vehicle_id, kind: f.vehicle_kind })),
  };
}

/** Product ids by units sold in the last 180 days. Demo orders do not count, so a new shop gets an empty list. */
export async function getBestSellers(): Promise<string[]> {
  "use cache";
  cacheTag("catalog");
  cacheLife("hours");
  if (!isConfigured) return [];
  const { data, error } = await publicClient().rpc("best_sellers", { p_limit: 8 });
  if (error) throw new Error(`Best sellers query failed: ${error.message}`);
  return data.map((row) => row.product_id);
}

export type Review = { id: string; author: string; rating: number; title: string; body: string; reply: string; createdAt: string };

export async function getReviews(productId: string): Promise<Review[]> {
  "use cache";
  cacheTag("reviews");
  cacheLife({ stale: 300, revalidate: 600, expire: 86400 });
  const { data, error } = await publicClient()
    .from("reviews")
    .select("id, author_name, rating, title, body, admin_reply, created_at")
    .eq("product_id", productId)
    .eq("status", "approved")
    .order("created_at", { ascending: false })
    .limit(100);
  if (error) throw new Error(`Reviews query failed: ${error.message}`);
  return data.map((r) => ({ id: r.id, author: r.author_name, rating: r.rating, title: r.title, body: r.body, reply: r.admin_reply, createdAt: r.created_at }));
}
