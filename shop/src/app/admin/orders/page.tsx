import type { Metadata } from "next";
import Link from "next/link";
import { AdminHead, FilterLinks, SearchBox, Table } from "@/components/admin/layout";
import { DemoTag, OrderTag, PayTag } from "@/components/admin/tags";
import { en, requireStaff } from "@/lib/admin";
import { formatDateTime, formatMdl } from "@/lib/format";
import { Constants } from "@/lib/supabase/database.types";

export const metadata: Metadata = { title: "Orders" };
const PAGE = 30;
const statuses = Constants.public.Enums.order_status;

/** PostgREST reads commas, brackets and quotes as part of the filter, so they never reach it. */
const clean = (text: string) => text.replace(/[^\p{L}\p{N}@.+\- ]/gu, "").trim().slice(0, 80);

export default async function OrdersPage({ searchParams }: PageProps<"/admin/orders">) {
  const { db } = await requireStaff();
  const query = await searchParams;
  const q = clean(String(query.q ?? ""));
  const status = statuses.find((s) => s === query.status);
  const page = Math.max(Number(query.page) || 1, 1);
  let list = db.from("orders").select("id, number, created_at, full_name, email, city, delivery_method, total, status, payment_method, payment_status, is_demo", { count: "exact" });
  if (status) list = list.eq("status", status);
  if (q) list = list.or(["number", "full_name", "email", "phone"].map((c) => `${c}.ilike.%${q}%`).join(","));
  const { data, count, error } = await list.order("created_at", { ascending: false }).range((page - 1) * PAGE, page * PAGE - 1);
  if (error) throw new Error(error.message);
  const pages = Math.ceil((count ?? 0) / PAGE);
  const link = (n: number) => `/admin/orders?${new URLSearchParams({ ...(status && { status }), ...(q && { q }), page: String(n) })}`;
  return (
    <>
      <AdminHead title="Orders" />
      <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
        <FilterLinks label="Status" base="/admin/orders" param="status" current={status ?? ""} options={[{ value: "", label: "All" }, ...statuses.map((s) => ({ value: s, label: en.order.statuses[s] }))]} keep={{ q }} />
        <SearchBox label="Number, name, e-mail or phone" value={q} keep={{ status }} />
      </div>
      <Table label="Orders" head={["Order", "Customer", "Delivery", "Payment", "Status", { label: "Total", right: true }]} empty={q || status ? "No orders match." : "No orders yet."}>
        {data.map((o) => (
          <tr key={o.id} className="relative hover:bg-white/4">
            <td><Link href={`/admin/orders/${o.id}`} className="font-medium after:absolute after:inset-0">{o.number}</Link><span className="block text-sm whitespace-nowrap text-fog">{formatDateTime(o.created_at, "en")}</span></td>
            <td>{o.full_name}<span className="block text-sm text-fog">{o.email}</span></td>
            <td>{o.delivery_method === "pickup" ? "Pickup" : o.city}</td>
            <td><PayTag status={o.payment_status} /><span className="mt-1 block text-sm text-fog">{en.checkout.methods[o.payment_method]}</span></td>
            <td><span className="flex flex-wrap gap-1.5"><OrderTag status={o.status} />{o.is_demo && <DemoTag />}</span></td>
            <td className="text-right whitespace-nowrap tabular-nums">{formatMdl(Number(o.total), "en")}</td>
          </tr>
        ))}
      </Table>
      {pages > 1 && <nav aria-label="Pages" className="mt-5 flex items-center gap-3">{page > 1 && <Link className="btn btn-ghost" href={link(page - 1)}>Newer</Link>}<span className="text-sm text-mist">Page {page} of {pages}</span>{page < pages && <Link className="btn btn-ghost" href={link(page + 1)}>Older</Link>}</nav>}
    </>
  );
}
