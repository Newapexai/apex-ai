"use client";

import { ArrowDown, ArrowUp, Plus, Trash2 } from "lucide-react";
import Image from "next/image";
import { useActionState, useId, useState } from "react";
import { ActionForm } from "@/components/ui/action-form";
import { Submit } from "@/components/ui/submit";
import type { I18nText } from "@/i18n/config";
import { saveProduct } from "@/lib/actions/admin/products";
import type { Enums, Tables } from "@/lib/supabase/database.types";
import { Check, I18nFields, Num, Select, Text } from "./fields";
import { Outcome } from "./form";
import { UploadButton } from "./image-field";
import { Panel } from "./layout";

type Full = { ro: string; ru: string; en: string };
const full = (t: I18nText | null | undefined): Full => ({ ro: t?.ro ?? "", ru: t?.ru ?? "", en: t?.en ?? "" });
type Variant = { key: string; id: string | null; sku: string; title: Full; image_url: string; price: string; stock: string; low_stock_threshold: string; is_active: boolean };
type Media = { key: string; type: "image" | "video"; url: string; poster_url: string; alt: Full; fit: "contain" | "cover"; source_url: string };
type Extra = { key: string; label: Full; value: Full };

export type EditorProduct = Omit<Tables<"products">, "name" | "summary" | "description" | "extra_specs"> & {
  name: I18nText; summary: I18nText | null; description: I18nText | null; extra_specs: { label: I18nText; value: I18nText }[];
  variants: (Omit<Tables<"product_variants">, "title"> & { title: I18nText | null })[];
  media: (Omit<Tables<"product_media">, "alt" | "fit"> & { alt: I18nText | null; fit: "contain" | "cover" })[];
  fits: { vehicle_id: string | null; vehicle_kind: Enums<"product_kind"> | null }[];
};
type Props = {
  product: EditorProduct | null; categories: { value: string; label: string; kind: string; vehicle: boolean }[]; brands: { value: string; label: string }[]; vehicles: { id: string; name: string; kind: string }[];
};

let counter = 0;
const newKey = () => `n${++counter}`;
const languages = [["ro", "Romanian"], ["ru", "Russian"], ["en", "English"]] as const;

export function ProductEditor(props: Props) {
  const [state, dispatch] = useActionState(saveProduct, {});
  return (
    <ActionForm action={dispatch}>
      {/* A saved product comes back with new ids for its versions, so the fields start over from it. */}
      <Fields key={props.product?.updated_at ?? "new"} {...props} />
      <div className="sticky bottom-0 z-10 -mx-4 mt-6 flex flex-wrap items-center gap-4 border-t border-line bg-ink/95 px-4 py-4 sm:-mx-8 sm:px-8">
        <Submit>{props.product ? "Save product" : "Create product"}</Submit>
        <Outcome state={state} />
      </div>
    </ActionForm>
  );
}

function Fields({ product: p, categories, brands, vehicles }: Props) {
  const [category, setCategory] = useState(p?.category_id ?? categories[0]?.value ?? "");
  const [variants, setVariants] = useState<Variant[]>(() =>
    p?.variants.map((v) => ({ key: v.id, id: v.id, sku: v.sku, title: full(v.title), image_url: v.image_url ?? "", price: v.price === null ? "" : String(v.price), stock: String(v.stock), low_stock_threshold: String(v.low_stock_threshold), is_active: v.is_active })) ??
    [{ key: "first", id: null, sku: "", title: full(null), image_url: "", price: "", stock: "0", low_stock_threshold: "2", is_active: true }]);
  const [media, setMedia] = useState<Media[]>(() => p?.media.map((m) => ({ key: m.id, type: m.type, url: m.url, poster_url: m.poster_url ?? "", alt: full(m.alt), fit: m.fit, source_url: m.source_url ?? "" })) ?? []);
  const [extras, setExtras] = useState<Extra[]>(() => p?.extra_specs.map((e, i) => ({ key: `e${i}`, label: full(e.label), value: full(e.value) })) ?? []);
  const [kinds, setKinds] = useState<string[]>(() => p?.fits.flatMap((f) => f.vehicle_kind ?? []) ?? []);
  const [models, setModels] = useState<string[]>(() => p?.fits.flatMap((f) => f.vehicle_id ?? []) ?? []);
  const isVehicle = categories.find((c) => c.value === category)?.vehicle ?? true;
  const triState = [{ value: "yes", label: "Yes" }, { value: "no", label: "No" }];
  const bool = (v: boolean | null | undefined) => (v === null || v === undefined ? "" : v ? "yes" : "no");
  const send = (list: { key: string }[]) => JSON.stringify(list, (k, v: unknown) => (k === "key" ? undefined : v));

  return (
    <div className="grid gap-5">
      <input type="hidden" name="id" value={p?.id ?? ""} />
      <input type="hidden" name="variants" value={send(variants)} />
      <input type="hidden" name="media" value={send(media)} />
      <input type="hidden" name="extra_specs" value={send(extras)} />
      {!isVehicle && <><input type="hidden" name="fits_kinds" value={JSON.stringify(kinds)} /><input type="hidden" name="fits_vehicles" value={JSON.stringify(models)} /></>}

      <Panel title="Basics">
        <div className="grid gap-5 md:grid-cols-3">
          <I18nFields label="Name" name="name" value={p?.name} required className="md:col-span-3" />
          <Select label="Category" name="category_id" options={categories} value={category} onChange={(event) => setCategory(event.target.value)} />
          <Select label="Brand" name="brand_id" options={brands} empty="No brand" defaultValue={p?.brand_id ?? ""} />
          <Text label="Web address" name="slug" required defaultValue={p?.slug} placeholder="kukirin-g2-max" hint="Small letters, digits and hyphens. Changing it breaks old links." />
          <Num label="Price, MDL" name="price" required defaultValue={p?.price} />
          <Num label="Earlier price, MDL" name="compare_at_price" defaultValue={p?.compare_at_price ?? ""} hint="Only a price you really charged before. Shown crossed out." />
          <Select label="State" name="status" defaultValue={p?.status ?? "draft"} options={[{ value: "draft", label: "Draft, hidden" }, { value: "active", label: "On sale" }, { value: "archived", label: "Archived, hidden" }]} />
          <Num label="Shipping weight, kg" name="shipping_weight_kg" defaultValue={p?.shipping_weight_kg ?? ""} hint="With packaging. Sets the delivery price." />
          <Num label="Warranty, months" name="warranty_months" step="1" defaultValue={p?.warranty_months ?? ""} hint="Leave empty if not agreed yet." />
          <div className="self-center"><Check label="Featured on the home page" name="is_featured" defaultChecked={p?.is_featured} /><Check label="Staff pick" name="is_staff_pick" defaultChecked={p?.is_staff_pick} /><Check label="Sample product" name="is_demo" defaultChecked={p?.is_demo} hint="Marked in the shop. Orders with it are not delivered or counted." /></div>
        </div>
      </Panel>

      <Panel title="Texts">
        <div className="grid gap-6">
          <I18nFields label="Short summary" name="summary" value={p?.summary} multiline rows={3} />
          <I18nFields label="Description" name="description" value={p?.description} multiline rows={8} hint="Start a line with ## for a heading or - for a list. The bank asks for a detailed description of every product." />
        </div>
      </Panel>

      <Panel title="Photos and videos" text="The first photo is the main one. “Whole product” suits a product on a white background; “Fill” suits a photo with scenery.">
        <ul className="grid gap-4">
          {media.map((m, i) => {
            const set = (change: Partial<Media>) => setMedia((all) => all.map((x) => (x.key === m.key ? { ...x, ...change } : x)));
            const move = (by: number) => setMedia((all) => { const next = [...all]; [next[i], next[i + by]] = [next[i + by], next[i]]; return next; });
            return (
              <li key={m.key} className="flex flex-wrap gap-4 rounded-md border border-line p-3">
                <span className="studio relative block size-28 shrink-0 overflow-hidden rounded-md">
                  {m.type === "image" ? <Image src={m.url} alt="" fill sizes="112px" unoptimized className={m.fit === "cover" ? "object-cover" : "object-contain p-1.5 mix-blend-multiply"} /> : <video src={m.url} muted preload="metadata" className="size-full object-cover" />}
                </span>
                <div className="grid min-w-60 flex-1 gap-3 md:grid-cols-3">
                  {m.type === "image" ? <Inline label="Shown as"><select value={m.fit} onChange={(event) => set({ fit: event.target.value as Media["fit"] })} className="field"><option value="contain">Whole product</option><option value="cover">Fill</option></select></Inline> : <Inline label="Cover picture address"><input value={m.poster_url} onChange={(event) => set({ poster_url: event.target.value })} className="field" /></Inline>}
                  <Inline label="Description for blind visitors (Romanian)"><input value={m.alt.ro} onChange={(event) => set({ alt: { ...m.alt, ro: event.target.value } })} className="field" /></Inline>
                  <Inline label="Source of the file"><input value={m.source_url} onChange={(event) => set({ source_url: event.target.value })} placeholder="https://" className="field" /></Inline>
                </div>
                <div className="flex gap-1 self-center">
                  <Tool label={`Move file ${i + 1} up`} disabled={i === 0} onClick={() => move(-1)}><ArrowUp /></Tool>
                  <Tool label={`Move file ${i + 1} down`} disabled={i === media.length - 1} onClick={() => move(1)}><ArrowDown /></Tool>
                  <Tool label={`Remove file ${i + 1}`} onClick={() => setMedia((all) => all.filter((x) => x.key !== m.key))}><Trash2 /></Tool>
                </div>
              </li>
            );
          })}
        </ul>
        {!media.length && <p className="text-mist">No photos yet.</p>}
        <div className="mt-4"><UploadButton label="Upload photos or videos" accept="image/webp,image/jpeg,image/png,image/avif,video/mp4,video/webm" multiple onDone={(file) => setMedia((all) => [...all, { key: newKey(), type: file.type, url: file.url, poster_url: "", alt: full(null), fit: "contain", source_url: "" }])} /></div>
      </Panel>

      <Panel title="Versions and stock" text="A product without colours or sizes has one version with an empty name.">
        <ul className="grid gap-4">
          {variants.map((v, i) => {
            const set = (change: Partial<Variant>) => setVariants((all) => all.map((x) => (x.key === v.key ? { ...x, ...change } : x)));
            return (
              <li key={v.key} className="rounded-md border border-line p-4">
                <div className="grid gap-3 md:grid-cols-4">
                  <Inline label="SKU"><input value={v.sku} required minLength={2} maxLength={64} onChange={(event) => set({ sku: event.target.value })} className="field" /></Inline>
                  {languages.map(([l, language]) => <Inline key={l} label={`Name, ${language}`}><input lang={l} value={v.title[l]} onChange={(event) => set({ title: { ...v.title, [l]: event.target.value } })} className="field" /></Inline>)}
                  <Inline label="Own price, MDL"><input type="number" min="0" step="any" value={v.price} placeholder="Same as product" onChange={(event) => set({ price: event.target.value })} className="field" /></Inline>
                  <Inline label={v.id ? "In stock (change under Inventory)" : "First stock"}><input type="number" min="0" step="1" value={v.stock} readOnly={!!v.id} disabled={!!v.id} onChange={(event) => set({ stock: event.target.value })} className="field" /></Inline>
                  <Inline label="Warn when at or below"><input type="number" min="0" step="1" value={v.low_stock_threshold} onChange={(event) => set({ low_stock_threshold: event.target.value })} className="field" /></Inline>
                  <Inline label="Own photo"><select value={v.image_url} onChange={(event) => set({ image_url: event.target.value })} className="field"><option value="">Main photo</option>{media.filter((m) => m.type === "image").map((m, n) => <option key={m.key} value={m.url}>Photo {n + 1}</option>)}{v.image_url && !media.some((m) => m.url === v.image_url) && <option value={v.image_url}>Current</option>}</select></Inline>
                </div>
                <div className="mt-3 flex items-center justify-between">
                  <label className="flex items-center gap-3 text-sm"><input type="checkbox" className="check" checked={v.is_active} onChange={(event) => set({ is_active: event.target.checked })} />Can be bought</label>
                  <Tool label={`Remove version ${i + 1}`} disabled={variants.length === 1} onClick={() => setVariants((all) => all.filter((x) => x.key !== v.key))}><Trash2 /></Tool>
                </div>
              </li>
            );
          })}
        </ul>
        <button type="button" className="btn btn-ghost mt-4" onClick={() => setVariants((all) => [...all, { key: newKey(), id: null, sku: "", title: full(null), image_url: "", price: "", stock: "0", low_stock_threshold: "2", is_active: true }])}><Plus className="size-4" aria-hidden />Add version</button>
      </Panel>

      {isVehicle && (
        <Panel title="Specifications" text="Enter what the maker publishes and leave the rest empty. The shop then says “Not published by the maker”.">
          <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
            <Num label="Motor power, W" name="motor_power_w" step="1" defaultValue={p?.motor_power_w ?? ""} />
            <Num label="Peak power, W" name="peak_power_w" step="1" defaultValue={p?.peak_power_w ?? ""} />
            <Select label="Motor" name="motor_layout" empty="Not published" defaultValue={p?.motor_layout ?? ""} options={[{ value: "hub", label: "Hub motor" }, { value: "dual_hub", label: "Two hub motors" }, { value: "mid", label: "Mid motor" }]} />
            <Num label="Top speed, km/h" name="top_speed_kmh" step="1" defaultValue={p?.top_speed_kmh ?? ""} />
            <Num label="Battery, V" name="battery_v" defaultValue={p?.battery_v ?? ""} />
            <Num label="Battery, Ah" name="battery_ah" defaultValue={p?.battery_ah ?? ""} />
            <Num label="Battery, Wh" name="battery_wh" step="1" defaultValue={p?.battery_wh ?? ""} />
            <Num label="Charging time, hours" name="charge_time_h" defaultValue={p?.charge_time_h ?? ""} />
            <Num label="Range, km" name="range_km" step="1" defaultValue={p?.range_km ?? ""} />
            <Num label="Weight, kg" name="weight_kg" defaultValue={p?.weight_kg ?? ""} />
            <Num label="Greatest load, kg" name="max_load_kg" step="1" defaultValue={p?.max_load_kg ?? ""} />
            <Num label="Tyre size, inches" name="tire_size_in" defaultValue={p?.tire_size_in ?? ""} />
            <Select label="Suspension" name="suspension" empty="Not published" defaultValue={p?.suspension ?? ""} options={[{ value: "none", label: "None" }, { value: "front", label: "Front" }, { value: "rear", label: "Rear" }, { value: "dual", label: "Front and rear" }]} />
            <Text label="Water protection" name="water_rating" maxLength={12} placeholder="IPX4" defaultValue={p?.water_rating ?? ""} />
            <Select label="Folds" name="is_foldable" empty="Not published" options={triState} defaultValue={bool(p?.is_foldable)} />
            <Select label="Battery comes out" name="removable_battery" empty="Not published" options={triState} defaultValue={bool(p?.removable_battery)} />
            <fieldset className="sm:col-span-2 xl:col-span-4"><legend className="label">Brakes</legend><div className="flex flex-wrap gap-x-6">{([["hydraulic_disc", "Hydraulic disc"], ["mechanical_disc", "Mechanical disc"], ["drum", "Drum"], ["electronic", "Electronic"], ["rim", "Rim"]] as const).map(([value, label]) => <Check key={value} label={label} name="brakes" value={value} defaultChecked={p?.brakes.includes(value)} />)}</div></fieldset>
          </div>
        </Panel>
      )}

      {!isVehicle && (
        <Panel title="Fits these vehicles" text="Decides where the product is recommended and what the compatibility list says.">
          <div className="flex flex-wrap gap-x-6">{([["scooter", "Every scooter"], ["ebike", "Every e-bike"], ["dirtbike", "Every dirt bike"]] as const).map(([value, label]) => <label key={value} className="flex items-center gap-3 py-1"><input type="checkbox" className="check" checked={kinds.includes(value)} onChange={(event) => setKinds((all) => (event.target.checked ? [...all, value] : all.filter((k) => k !== value)))} />{label}</label>)}</div>
          <div className="mt-4 grid gap-x-6 border-t border-line pt-4 sm:grid-cols-2 xl:grid-cols-3">{vehicles.filter((v) => !kinds.includes(v.kind)).map((v) => <label key={v.id} className="flex items-center gap-3 py-1"><input type="checkbox" className="check" checked={models.includes(v.id)} onChange={(event) => setModels((all) => (event.target.checked ? [...all, v.id] : all.filter((m) => m !== v.id)))} />{v.name}</label>)}</div>
        </Panel>
      )}

      <Panel title="More details" text="Rows added to the specification table, such as frame material or handlebar height.">
        <ul className="grid gap-4">
          {extras.map((e, i) => {
            const set = (part: "label" | "value", l: keyof Full, value: string) => setExtras((all) => all.map((x) => (x.key === e.key ? { ...x, [part]: { ...x[part], [l]: value } } : x)));
            return (
              <li key={e.key} className="flex gap-3 rounded-md border border-line p-4">
                <div className="grid flex-1 gap-3 md:grid-cols-3">{(["label", "value"] as const).flatMap((part) => languages.map(([l, language]) => <Inline key={part + l} label={`${part === "label" ? "Name" : "Value"}, ${language}`}><input lang={l} value={e[part][l]} onChange={(event) => set(part, l, event.target.value)} className="field" /></Inline>))}</div>
                <Tool label={`Remove detail ${i + 1}`} onClick={() => setExtras((all) => all.filter((x) => x.key !== e.key))}><Trash2 /></Tool>
              </li>
            );
          })}
        </ul>
        <button type="button" className="btn btn-ghost mt-4 first:mt-0" onClick={() => setExtras((all) => [...all, { key: newKey(), label: full(null), value: full(null) }])}><Plus className="size-4" aria-hidden />Add detail</button>
        <Text label="Where the specifications come from" name="spec_source_url" type="url" placeholder="https://" defaultValue={p?.spec_source_url ?? ""} className="mt-6" hint="Only staff see this." />
      </Panel>
    </div>
  );
}

const Inline = ({ label, children }: { label: string; children: React.ReactNode }) => <label className="flex flex-col justify-end"><span className="mb-1.5 block text-sm text-mist">{label}</span>{children}</label>;

function Tool({ label, children, ...button }: { label: string } & React.ComponentProps<"button">) {
  const id = useId();
  return <button type="button" aria-labelledby={id} title={label} className="grid size-11 shrink-0 place-items-center rounded-md text-mist hover:bg-white/8 hover:text-white disabled:opacity-30 [&_svg]:size-4" {...button}><span id={id} className="sr-only">{label}</span>{children}</button>;
}
