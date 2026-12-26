import type { Metadata } from "next";
import { Disclosure } from "@/components/admin/disclosure";
import { Check, Num, Select, Text } from "@/components/admin/fields";
import { ActionButton, AdminForm } from "@/components/admin/form";
import { AdminHead, Tag } from "@/components/admin/layout";
import { deleteDiscount, saveDiscount } from "@/lib/actions/admin/shop";
import { name, requireStaff } from "@/lib/admin";
import { formatMdl } from "@/lib/format";
import type { Tables } from "@/lib/supabase/database.types";

export const metadata: Metadata = { title: "Discounts" };
type Discount = Tables<"discounts">;

const local = (iso: string | null) => (iso ? new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Chisinau", dateStyle: "short", timeStyle: "short" }).format(new Date(iso)).replace(" ", "T") : "");
const worth = (d: Discount) => (d.type === "percent" ? `${Number(d.value)}% off` : d.type === "fixed" ? `${formatMdl(Number(d.value), "en")} off` : "Free delivery");
function state(d: Discount, now: number) {
  if (!d.is_active) return <Tag>Off</Tag>;
  if (d.starts_at && Date.parse(d.starts_at) > now) return <Tag tone="wait">Not started</Tag>;
  if (d.ends_at && Date.parse(d.ends_at) < now) return <Tag tone="bad">Ended</Tag>;
  if (d.usage_limit && d.times_used >= d.usage_limit) return <Tag tone="bad">Used up</Tag>;
  return <Tag tone="good">Active</Tag>;
}

function DiscountForm({ d, categories }: { d?: Discount; categories: { value: string; label: string }[] }) {
  return (
    <AdminForm action={saveDiscount} submit={d ? "Save" : "Add code"} className="grid gap-5 md:grid-cols-3" extra={d && <ActionButton action={deleteDiscount.bind(null, d.id)} confirm={`Delete ${d.code}?`} className="btn btn-quiet text-signal">Delete</ActionButton>}>
      <input type="hidden" name="id" value={d?.id ?? ""} />
      <Text label="Code" name="code" required maxLength={32} defaultValue={d?.code} className="[&_input]:uppercase" />
      <Select label="Kind" name="type" defaultValue={d?.type ?? "percent"} options={[{ value: "percent", label: "Percent off" }, { value: "fixed", label: "Amount off, MDL" }, { value: "free_shipping", label: "Free delivery" }]} />
      <Num label="How much" name="value" defaultValue={d && Number(d.value) ? d.value : ""} hint="Percent or MDL. Leave empty for free delivery." />
      <Num label="Smallest order, MDL" name="min_subtotal" defaultValue={d && Number(d.min_subtotal) ? d.min_subtotal : ""} />
      <Select label="Applies to" name="category_id" empty="Everything" options={categories} defaultValue={d?.category_id ?? ""} />
      <Text label="Note for staff" name="description" maxLength={200} defaultValue={d?.description} />
      <Text label="Starts" name="starts_at" type="datetime-local" defaultValue={local(d?.starts_at ?? null)} />
      <Text label="Ends" name="ends_at" type="datetime-local" defaultValue={local(d?.ends_at ?? null)} hint="Moldovan time." />
      <span className="max-md:hidden" />
      <Num label="Uses in total" name="usage_limit" step="1" min="1" defaultValue={d?.usage_limit ?? ""} hint="Empty means no limit." />
      <Num label="Uses per customer" name="per_customer_limit" step="1" min="1" defaultValue={d?.per_customer_limit ?? ""} hint="Counted by e-mail address." />
      <Check label="Switched on" name="is_active" defaultChecked={d?.is_active ?? true} className="self-center" />
    </AdminForm>
  );
}

export default async function DiscountsPage() {
  const { db } = await requireStaff();
  const [{ data: discounts, error }, { data: categories }] = await Promise.all([db.from("discounts").select("*").order("created_at", { ascending: false }), db.from("categories").select("id, name").order("sort")]);
  if (error) throw new Error(error.message);
  const options = categories?.map((c) => ({ value: c.id, label: name(c.name) })) ?? [];
  // eslint-disable-next-line react-hooks/purity -- rendered once per request, on the server
  const now = Date.now();
  return (
    <>
      <AdminHead title="Discounts" text="Codes customers enter in the cart. To lower one product's price, set an earlier price on the product instead." />
      <div className="grid gap-3">
        <Disclosure summary={<span className="text-mist">New code</span>}><DiscountForm key={discounts.length} categories={options} /></Disclosure>
        {discounts.map((d) => <Disclosure key={d.id} summary={<><span className="font-medium">{d.code}</span><span className="text-mist">{worth(d)}</span>{state(d, now)}<span className="ml-auto text-sm text-fog">Used {d.times_used}{d.usage_limit ? ` of ${d.usage_limit}` : ""} times</span></>}><DiscountForm d={d} categories={options} /></Disclosure>)}
      </div>
      {!discounts.length && <p className="mt-6 text-mist">No codes yet.</p>}
    </>
  );
}
