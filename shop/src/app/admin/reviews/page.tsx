import type { Metadata } from "next";
import Link from "next/link";
import { Area, Select } from "@/components/admin/fields";
import { AdminForm } from "@/components/admin/form";
import { AdminHead, FilterLinks, Tag } from "@/components/admin/layout";
import { Stars } from "@/components/ui/stars";
import { moderateReview } from "@/lib/actions/admin/shop";
import { name, requireStaff } from "@/lib/admin";
import { formatDate } from "@/lib/format";

export const metadata: Metadata = { title: "Reviews" };
const tabs = [["pending", "Waiting"], ["approved", "Published"], ["rejected", "Rejected"]] as const;

export default async function ReviewsPage({ searchParams }: PageProps<"/admin/reviews">) {
  const { db } = await requireStaff();
  const query = await searchParams;
  const status = tabs.find(([s]) => s === query.status)?.[0] ?? "pending";
  const { data, error } = await db.from("reviews").select("*, products (name, slug)").eq("status", status).order("created_at", { ascending: false }).limit(100);
  if (error) throw new Error(error.message);
  return (
    <>
      <AdminHead title="Reviews" text="Only customers whose order was delivered can write one. Publish critical reviews too, and answer them; reject only insults, advertising and personal data." />
      <div className="mb-6"><FilterLinks label="Reviews" base="/admin/reviews" param="status" current={status} options={tabs.map(([value, label]) => ({ value, label }))} /></div>
      {data.length ? (
        <ul className="grid gap-5">
          {data.map((r) => (
            <li key={r.id} className="grid gap-6 rounded-lg border border-line bg-coal p-5 lg:grid-cols-2">
              <div>
                <p className="flex flex-wrap items-center gap-3"><Stars value={r.rating} label={`${r.rating} out of 5`} /><Tag>{r.author_name || "No name"}</Tag><span className="text-sm text-fog">{formatDate(r.created_at, "en")}</span></p>
                <p className="mt-3 text-sm"><Link className="link" href={`/en/product/${r.products.slug}`} prefetch={false} target="_blank">{name(r.products.name)}</Link></p>
                {r.title && <p className="mt-3 font-semibold">{r.title}</p>}
                <p className="mt-2 whitespace-pre-line text-mist">{r.body}</p>
              </div>
              <AdminForm action={moderateReview.bind(null, r.id)} className="grid content-start gap-4">
                <Select label="Decision" name="status" options={[{ value: "approved", label: "Publish" }, { value: "rejected", label: "Reject" }]} defaultValue={r.status === "rejected" ? "rejected" : "approved"} />
                <Area label="Public answer from the shop" name="admin_reply" maxLength={2000} rows={3} defaultValue={r.admin_reply} />
              </AdminForm>
            </li>
          ))}
        </ul>
      ) : <p className="border-t border-line py-8 text-mist">{status === "pending" ? "No reviews are waiting." : "None here."}</p>}
    </>
  );
}
