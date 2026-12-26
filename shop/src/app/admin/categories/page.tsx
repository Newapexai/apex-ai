import type { Metadata } from "next";
import { Disclosure } from "@/components/admin/disclosure";
import { Check, I18nFields, Num, Select, Text } from "@/components/admin/fields";
import { ActionButton, AdminForm } from "@/components/admin/form";
import { ImageField } from "@/components/admin/image-field";
import { AdminHead, Tag } from "@/components/admin/layout";
import type { I18nText } from "@/i18n/config";
import { deleteBrand, deleteCategory, saveBrand, saveCategory } from "@/lib/actions/admin/shop";
import { en, name, requireStaff } from "@/lib/admin";
import { Constants, type Tables } from "@/lib/supabase/database.types";

export const metadata: Metadata = { title: "Categories and brands" };
const kinds = Constants.public.Enums.product_kind.map((k) => ({ value: k, label: en.kindsPlural[k] }));
const address = "Small letters, digits and hyphens. Changing it breaks old links.";

function CategoryForm({ c }: { c?: Tables<"categories"> }) {
  return (
    <AdminForm action={saveCategory} submit={c ? "Save" : "Add category"} className="grid gap-5 md:grid-cols-3" extra={c && <ActionButton action={deleteCategory.bind(null, c.id)} confirm={`Delete “${name(c.name)}”?`} className="btn btn-quiet text-signal">Delete</ActionButton>}>
      <input type="hidden" name="id" value={c?.id ?? ""} />
      <I18nFields label="Name" name="name" value={c?.name as I18nText} required className="md:col-span-3" />
      <I18nFields label="Description" name="description" value={c?.description as I18nText | null} multiline rows={2} className="md:col-span-3" />
      <Text label="Web address" name="slug" required defaultValue={c?.slug} hint={address} />
      <Select label="Kind of product" name="kind" options={kinds} defaultValue={c?.kind} hint="Decides which filters and fields apply." />
      <Num label="Position" name="sort" step="1" defaultValue={c?.sort ?? 0} />
      <ImageField label="Photo" name="image_url" value={c?.image_url ?? ""} className="md:col-span-2" />
      <Check label="Visible in the shop" name="is_active" defaultChecked={c?.is_active ?? true} className="self-end" />
    </AdminForm>
  );
}
function BrandForm({ b }: { b?: Tables<"brands"> }) {
  return (
    <AdminForm action={saveBrand} submit={b ? "Save" : "Add brand"} className="grid gap-5 md:grid-cols-3" extra={b && <ActionButton action={deleteBrand.bind(null, b.id)} confirm={`Delete “${b.name}”? Its products stay, without a brand.`} className="btn btn-quiet text-signal">Delete</ActionButton>}>
      <input type="hidden" name="id" value={b?.id ?? ""} />
      <Text label="Name" name="name" required maxLength={80} defaultValue={b?.name} />
      <Text label="Web address" name="slug" required defaultValue={b?.slug} />
      <Num label="Position" name="sort" step="1" defaultValue={b?.sort ?? 0} />
    </AdminForm>
  );
}

export default async function CategoriesPage() {
  const { db } = await requireStaff();
  const [{ data: categories, error }, { data: brands }, { data: products }] = await Promise.all([db.from("categories").select("*").order("sort"), db.from("brands").select("*").order("sort"), db.from("products").select("category_id, brand_id").neq("status", "archived")]);
  if (error) throw new Error(error.message);
  const count = (key: "category_id" | "brand_id", id: string) => { const n = products?.filter((p) => p[key] === id).length ?? 0; return <span className="ml-auto text-sm text-fog">{n} {n === 1 ? "product" : "products"}</span>; };
  return (
    <>
      <AdminHead title="Categories and brands" />
      <h2 className="mb-4 text-3xl">Categories</h2>
      <div className="grid gap-3">
        {categories.map((c) => <Disclosure key={c.id} summary={<><span className="font-medium">{name(c.name)}</span>{!c.is_active && <Tag>Hidden</Tag>}{count("category_id", c.id)}</>}><CategoryForm c={c} /></Disclosure>)}
        <Disclosure summary={<span className="text-mist">New category</span>}><CategoryForm key={categories.length} /></Disclosure>
      </div>
      <h2 className="mt-12 mb-4 text-3xl">Brands</h2>
      <div className="grid gap-3">
        {brands?.map((b) => <Disclosure key={b.id} summary={<><span className="font-medium">{b.name}</span>{count("brand_id", b.id)}</>}><BrandForm b={b} /></Disclosure>)}
        <Disclosure summary={<span className="text-mist">New brand</span>}><BrandForm key={brands?.length} /></Disclosure>
      </div>
    </>
  );
}
