import type { Metadata } from "next";
import Link from "next/link";
import { RoleForm } from "@/components/admin/role-form";
import { AdminHead, SearchBox, Table, Tag } from "@/components/admin/layout";
import { requireStaff } from "@/lib/admin";
import { formatDate, formatMdl } from "@/lib/format";

export const metadata: Metadata = { title: "Customers" };

export default async function CustomersPage({ searchParams }: PageProps<"/admin/customers">) {
  const { db, isAdmin, user } = await requireStaff();
  const q = String((await searchParams).q ?? "").trim().slice(0, 80);
  const { data, error } = await db.rpc("customer_list", { p_search: q, p_limit: 200 });
  if (error) throw new Error(error.message);
  return (
    <>
      <AdminHead title="Customers" text="Accounts and people who ordered as guests. Orders and amounts leave out sample orders." />
      <div className="mb-5"><SearchBox label="Name, e-mail or phone" value={q} /></div>
      <Table label="Customers" head={["Customer", "Phone", { label: "Orders", right: true }, { label: "Paid", right: true }, "Last order", "Access"]} empty={q ? "Nobody matches." : "No customers yet."}>
        {data.map((c) => (
          <tr key={c.email}>
            <td><span className="font-medium">{c.full_name || "No name"}</span><span className="block text-sm text-fog">{c.email}</span></td>
            <td className="whitespace-nowrap">{c.phone && <a className="link" href={`tel:${c.phone.replace(/[^\d+]/g, "")}`}>{c.phone}</a>}</td>
            <td className="text-right tabular-nums">{c.last_order ? <Link className="link" href={`/admin/orders?q=${encodeURIComponent(c.email)}`}>{c.orders}</Link> : 0}</td>
            <td className="text-right whitespace-nowrap tabular-nums">{formatMdl(Number(c.spent), "en")}</td>
            <td className="whitespace-nowrap text-mist">{c.last_order ? formatDate(c.last_order, "en") : "None"}</td>
            <td>{!c.user_id ? <Tag>Guest</Tag> : isAdmin && c.user_id !== user.id ? <RoleForm userId={c.user_id} role={c.role} name={c.full_name || c.email} /> : <Tag>{c.role === "customer" ? "Customer" : c.role === "staff" ? "Staff" : "Admin"}{c.user_id === user.id && ", you"}</Tag>}</td>
          </tr>
        ))}
      </Table>
      <p className="mt-5 max-w-prose text-sm text-fog">Staff manage orders, products and content. Admins also change settings and other people&apos;s access.</p>
    </>
  );
}
