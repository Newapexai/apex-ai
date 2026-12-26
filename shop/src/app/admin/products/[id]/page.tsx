import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { z } from "zod";
import { ActionButton } from "@/components/admin/form";
import { AdminHead } from "@/components/admin/layout";
import { type EditorProduct, ProductEditor } from "@/components/admin/product-editor";
import type { I18nText } from "@/i18n/config";
import { deleteProduct } from "@/lib/actions/admin/products";
import { name, requireStaff } from "@/lib/admin";
import { isVehicle } from "@/lib/catalog/types";

export const metadata: Metadata = { title: "Product" };

export default async function ProductPage({ params, searchParams }: PageProps<"/admin/products/[id]">) {
  const { db } = await requireStaff();
  const [{ id }, query] = await Promise.all([params, searchParams]);
  const isNew = id === "new";
  if (!isNew && !z.uuid().safeParse(id).success) notFound();
  const [{ data: categories }, { data: brands }, { data: vehicles }, found] = await Promise.all([
    db.from("categories").select("id, name, kind").order("sort"),
    db.from("brands").select("id, name").order("sort"),
    db.from("products").select("id, name, categories!inner (kind)").in("categories.kind", ["scooter", "ebike", "dirtbike"]).neq("status", "archived").order("slug"),
    isNew ? null : db.from("products").select("*, product_variants (*), product_media (*), compatibility!compatibility_accessory_id_fkey (vehicle_id, vehicle_kind)").eq("id", id).maybeSingle(),
  ]);
  const row = found?.data;
  if (!isNew && !row) notFound();
  const product: EditorProduct | null = row
    ? {
        ...row, name: row.name as I18nText, summary: row.summary as I18nText | null, description: row.description as I18nText | null, extra_specs: row.extra_specs as { label: I18nText; value: I18nText }[],
        variants: [...row.product_variants].sort((a, b) => a.sort - b.sort).map((v) => ({ ...v, title: v.title as I18nText | null })),
        media: [...row.product_media].sort((a, b) => a.sort - b.sort).map((m) => ({ ...m, alt: m.alt as I18nText | null, fit: m.fit === "cover" ? "cover" : "contain" })),
        fits: row.compatibility,
      }
    : null;
  return (
    <>
      <AdminHead title={product ? name(product.name) : "New product"} back={{ href: "/admin/products", label: "All products" }}>
        {product?.status === "active" && <a href={`/en/product/${product.slug}`} target="_blank" className="btn btn-ghost">View in shop</a>}
        {product && <ActionButton action={deleteProduct.bind(null, product.id)} confirm="Delete this product for good? Past orders keep its name and price. To only take it off sale, set its state to Archived." className="btn btn-quiet text-signal">Delete</ActionButton>}
      </AdminHead>
      {query.created === "1" && <p role="status" className="mb-6 rounded-lg border border-ok/50 px-5 py-3">Product created.</p>}
      <ProductEditor product={product} categories={(categories ?? []).map((c) => ({ value: c.id, label: name(c.name), kind: c.kind, vehicle: isVehicle(c.kind) }))} brands={(brands ?? []).map((b) => ({ value: b.id, label: b.name }))} vehicles={(vehicles ?? []).map((v) => ({ id: v.id, name: name(v.name), kind: v.categories.kind }))} />
    </>
  );
}
