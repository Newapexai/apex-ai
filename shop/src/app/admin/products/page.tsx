import { Plus } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { AdminHead, FilterLinks, SearchBox, Table, Tag } from "@/components/admin/layout";
import { DemoTag } from "@/components/admin/tags";
import { LinePhoto } from "@/components/cart/line-photo";
import { name, requireStaff } from "@/lib/admin";
import { formatMdl } from "@/lib/format";

export const metadata: Metadata = { title: "Products" };
const states = { active: ["On sale", "good"], draft: ["Draft", "wait"], archived: ["Archived", "neutral"] } as const;

export default async function ProductsPage({ searchParams }: PageProps<"/admin/products">) {
  const { db } = await requireStaff();
  const query = await searchParams;
  const q = String(query.q ?? "").trim().toLowerCase();
  const [{ data, error }, { data: categories }] = await Promise.all([
    db.from("products").select("id, slug, name, status, price, compare_at_price, is_demo, is_featured, is_staff_pick, category_id, brands (name), product_variants (stock, sku), product_media (url, type, sort)").order("created_at", { ascending: false }).limit(1000),
    db.from("categories").select("id, slug, name").order("sort"),
  ]);
  if (error) throw new Error(error.message);
  const category = categories?.find((c) => c.slug === query.category);
  const rows = data.filter((p) => (!category || p.category_id === category.id) && (!q || `${name(p.name)} ${p.brands?.name} ${p.product_variants.map((v) => v.sku).join(" ")}`.toLowerCase().includes(q)));
  return (
    <>
      <AdminHead title="Products"><Link href="/admin/products/new" className="btn btn-primary"><Plus className="size-4" aria-hidden />New product</Link></AdminHead>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
        <FilterLinks label="Category" base="/admin/products" param="category" current={category?.slug ?? ""} keep={{ q }} options={[{ value: "", label: "All", count: data.length }, ...(categories ?? []).map((c) => ({ value: c.slug, label: name(c.name), count: data.filter((p) => p.category_id === c.id).length }))]} />
        <SearchBox label="Name, brand or SKU" value={q} keep={{ category: category?.slug }} />
      </div>
      <Table label="Products" head={["Product", "State", { label: "Price", right: true }, { label: "Stock", right: true }]} empty="No products match.">
        {rows.map((p) => {
          const stock = p.product_variants.reduce((sum, v) => sum + v.stock, 0);
          return (
            <tr key={p.id} className="relative hover:bg-white/4">
              <td><span className="flex items-center gap-4"><LinePhoto src={[...p.product_media].filter((m) => m.type === "image").sort((a, b) => a.sort - b.sort)[0]?.url ?? null} className="size-12" /><span><Link href={`/admin/products/${p.id}`} className="font-medium after:absolute after:inset-0">{name(p.name)}</Link><span className="block text-sm text-fog">{[p.brands?.name, p.product_variants.length > 1 && `${p.product_variants.length} versions`].filter(Boolean).join(", ")}</span></span></span></td>
              <td><span className="flex flex-wrap gap-1.5"><Tag tone={states[p.status][1]}>{states[p.status][0]}</Tag>{p.is_demo && <DemoTag />}{p.is_featured && <Tag>Featured</Tag>}{p.is_staff_pick && <Tag>Staff pick</Tag>}</span></td>
              <td className="text-right whitespace-nowrap tabular-nums">{formatMdl(Number(p.price), "en")}{p.compare_at_price && <s className="block text-sm text-fog">{formatMdl(Number(p.compare_at_price), "en")}</s>}</td>
              <td className={`text-right tabular-nums ${stock === 0 ? "text-signal" : ""}`}>{stock}</td>
            </tr>
          );
        })}
      </Table>
    </>
  );
}
