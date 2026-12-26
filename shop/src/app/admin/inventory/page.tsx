import type { Metadata } from "next";
import Link from "next/link";
import { AdminHead, FilterLinks, Panel, SearchBox, Table } from "@/components/admin/layout";
import { StockForm } from "@/components/admin/stock-form";
import { LinePhoto } from "@/components/cart/line-photo";
import { name, requireStaff } from "@/lib/admin";
import { formatDateTime } from "@/lib/format";

export const metadata: Metadata = { title: "Inventory" };

const reasons: Record<string, string> = { order: "Order", cancelled: "Order cancelled", returned: "Order returned", "first stock": "First stock" };

export default async function InventoryPage({ searchParams }: PageProps<"/admin/inventory">) {
  const { db } = await requireStaff();
  const query = await searchParams;
  const q = String(query.q ?? "").trim().toLowerCase();
  const show = query.show === "low" || query.show === "out" ? query.show : "";
  const [{ data: variants, error }, { data: moves }] = await Promise.all([
    db.from("product_variants").select("id, sku, title, stock, low_stock_threshold, is_active, image_url, products!inner (id, name, status, product_media (url, type, sort))").neq("products.status", "archived").limit(1000),
    db.from("inventory_movements").select("id, delta, stock_after, reason, created_at, order_id, product_variants (sku, title, products (name))").order("created_at", { ascending: false }).order("id", { ascending: false }).limit(25),
  ]);
  if (error) throw new Error(error.message);
  const all = variants.map((v) => ({
    ...v, label: [name(v.products.name), v.title && name(v.title)].filter(Boolean).join(", "), state: v.stock === 0 ? "out" : v.stock <= v.low_stock_threshold ? "low" : "",
    photo: v.image_url ?? [...v.products.product_media].filter((m) => m.type === "image").sort((a, b) => a.sort - b.sort)[0]?.url ?? null,
  }));
  const rows = all.filter((v) => (!show || v.state === show) && (!q || `${v.label} ${v.sku}`.toLowerCase().includes(q))).sort((a, b) => a.label.localeCompare(b.label));
  const count = (state: string) => all.filter((v) => v.state === state).length;
  return (
    <>
      <AdminHead title="Inventory" text="Orders take stock and cancellations return it. Record everything else here, so the history explains every number." />
      <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
        <FilterLinks label="Stock" base="/admin/inventory" param="show" current={show} keep={{ q }} options={[{ value: "", label: "All", count: all.length }, { value: "low", label: "Running low", count: count("low") }, { value: "out", label: "Sold out", count: count("out") }]} />
        <SearchBox label="Product or SKU" value={q} keep={{ show }} />
      </div>
      <Table label="Stock" head={["Product", "SKU", { label: "In stock", right: true }, "Change"]} empty="Nothing matches.">
        {rows.map((v) => (
          <tr key={v.id}>
            <td><span className="flex items-center gap-3"><LinePhoto src={v.photo} className="size-11" /><Link href={`/admin/products/${v.products.id}`} className="min-w-40 font-medium underline-offset-4 hover:underline">{v.label}</Link></span></td>
            <td className="text-sm whitespace-nowrap text-mist">{v.sku}</td>
            <td className={`text-right text-lg tabular-nums ${v.state === "out" ? "text-signal" : v.state === "low" ? "text-warn" : ""}`}>{v.stock}{v.state && <span className="block text-xs">{v.state === "out" ? "Sold out" : "Low"}</span>}</td>
            <td><StockForm variantId={v.id} label={v.label} /></td>
          </tr>
        ))}
      </Table>
      <Panel title="Latest changes" className="mt-8">
        {moves?.length ? (
          <ul className="divide-y divide-line">
            {moves.map((m) => (
              <li key={m.id} className="flex flex-wrap items-baseline gap-x-5 gap-y-1 py-2.5"><span className="w-40 text-sm text-fog">{formatDateTime(m.created_at, "en")}</span><span className={`w-12 text-right font-medium tabular-nums ${m.delta > 0 ? "text-ok" : ""}`}>{m.delta > 0 ? "+" : "−"}{Math.abs(m.delta)}</span><span className="mr-auto">{name(m.product_variants?.products?.name)}<span className="text-mist">, {m.order_id ? <Link className="link" href={`/admin/orders/${m.order_id}`}>{reasons[m.reason] ?? m.reason}</Link> : (reasons[m.reason] ?? m.reason)}</span></span><span className="text-sm text-fog">{m.stock_after} after</span></li>
            ))}
          </ul>
        ) : <p className="text-mist">No changes yet.</p>}
      </Panel>
    </>
  );
}
