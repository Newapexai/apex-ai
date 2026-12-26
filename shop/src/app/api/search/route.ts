import type { NextRequest } from "next/server";
import { getDictionary } from "@/i18n";
import { defaultLocale, isLocale, pick } from "@/i18n/config";
import type { Suggestion } from "@/components/site/search-dialog";
import { getCatalog } from "@/lib/catalog/queries";
import { searchProducts } from "@/lib/catalog/search";

export async function GET(request: NextRequest) {
  const params = request.nextUrl.searchParams;
  const requested = params.get("l") ?? "";
  const locale = isLocale(requested) ? requested : defaultLocale;
  const query = (params.get("q") ?? "").trim().slice(0, 80);
  if (query.length < 2) return Response.json([]);
  const t = getDictionary(locale);
  const { products } = await getCatalog();
  const found: Suggestion[] = searchProducts(products, query).slice(0, 7).map((p) => {
    const photo = p.media.find((m) => m.type === "image");
    return {
      slug: p.slug, name: pick(p.name, locale), kind: pick(p.category.name, locale) || t.kinds[p.kind], price: p.price, image: photo?.url ?? null,
      fit: photo?.fit ?? "contain",
    };
  });
  return Response.json(found, { headers: { "Cache-Control": "public, max-age=60, s-maxage=300" } });
}
