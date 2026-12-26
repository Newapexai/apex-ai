import type { Metadata } from "next";
import { Disclosure } from "@/components/admin/disclosure";
import { Check, I18nFields, Num, Text } from "@/components/admin/fields";
import { ActionButton, AdminForm } from "@/components/admin/form";
import { AdminHead, Panel, Tag } from "@/components/admin/layout";
import type { I18nText } from "@/i18n/config";
import { deleteZone, fetchRate, removeDemo, saveBank, saveDemoMode, savePayments, saveRate, saveStore, saveZone } from "@/lib/actions/admin/content";
import { name, requireStaff } from "@/lib/admin";
import { formatDate, formatMdl } from "@/lib/format";
import { maibReady } from "@/lib/payments/maib";
import { regionOptions } from "@/lib/regions";
import { getSettings } from "@/lib/settings";
import { bankSchema } from "@/lib/settings-schema";
import type { Tables } from "@/lib/supabase/database.types";

export const metadata: Metadata = { title: "Settings" };

function ZoneForm({ z }: { z?: Tables<"shipping_zones"> }) {
  return (
    <AdminForm action={saveZone} submit={z ? "Save" : "Add zone"} className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4" extra={z && <ActionButton action={deleteZone.bind(null, z.id)} confirm={`Delete “${name(z.name)}”? The shop will no longer deliver there.`} className="btn btn-quiet text-signal">Delete</ActionButton>}>
      <input type="hidden" name="id" value={z?.id ?? ""} />
      <I18nFields label="Name" name="name" value={z?.name as I18nText} required className="col-span-full" />
      <Num label="Price, MDL" name="base_price" required defaultValue={z?.base_price} />
      <Num label="Covers up to, kg" name="included_kg" defaultValue={z?.included_kg ?? 5} />
      <Num label="Each extra kg, MDL" name="price_per_extra_kg" defaultValue={z?.price_per_extra_kg ?? 0} />
      <Num label="Free from, MDL" name="free_over" defaultValue={z?.free_over ?? ""} hint="Empty means never free." />
      <Num label="Shortest time, days" name="eta_min_days" step="1" defaultValue={z?.eta_min_days ?? 1} />
      <Num label="Longest time, days" name="eta_max_days" step="1" defaultValue={z?.eta_max_days ?? 3} />
      <Num label="Position" name="sort" step="1" defaultValue={z?.sort ?? 0} />
      <div className="self-center"><Check label="Cash on delivery" name="cod_allowed" defaultChecked={z?.cod_allowed ?? true} /><Check label="Active" name="is_active" defaultChecked={z?.is_active ?? true} /></div>
      <fieldset className="col-span-full"><legend className="label">Districts and municipalities</legend><div className="grid grid-cols-2 gap-x-4 sm:grid-cols-3 lg:grid-cols-5">{regionOptions("ro").map((r) => <Check key={r.value} label={r.label} name="regions" value={r.value} defaultChecked={z?.regions.includes(r.value)} />)}</div></fieldset>
    </AdminForm>
  );
}

export default async function SettingsPage() {
  const { db, isAdmin } = await requireStaff();
  const [{ store, commerce }, { data: bankRow }, { data: zones, error }] = await Promise.all([getSettings(), db.from("store_settings").select("value").eq("key", "bank").maybeSingle(), db.from("shipping_zones").select("*").order("sort")]);
  if (error) throw new Error(error.message);
  const bank = bankSchema.safeParse(bankRow?.value).data ?? { beneficiary: "", iban: "", bank: "", bic: "" };
  return (
    <>
      <AdminHead title="Settings" text={isAdmin ? undefined : "Only admins can save these. Delivery zones are open to all staff."} />
      <div className="grid gap-5">
        <Panel title="Shop" id="store" text="Shown in the header, the footer, the contact page and e-mails. Empty fields are left out.">
          <AdminForm action={saveStore} className="grid gap-5 md:grid-cols-3">
            <Text label="Shop name" name="name" required maxLength={60} defaultValue={store.name} />
            <Text label="Company name" name="legal_name" defaultValue={store.legal_name} placeholder="Exemplu SRL" />
            <Text label="IDNO" name="idno" maxLength={20} defaultValue={store.idno} />
            <Text label="E-mail" name="email" type="email" defaultValue={store.email} hint="New orders and messages arrive here." />
            <Text label="Phone" name="phone" defaultValue={store.phone} />
            <Text label="Address" name="address" defaultValue={store.address} />
            <Text label="Pickup address" name="pickup_address" defaultValue={store.pickup_address} />
            <Text label="Map link" name="map_url" type="url" defaultValue={store.map_url} />
            <Text label="Facebook" name="facebook" type="url" defaultValue={store.facebook} />
            <Text label="Instagram" name="instagram" type="url" defaultValue={store.instagram} />
            <Text label="Telegram" name="telegram" type="url" defaultValue={store.telegram} />
            <I18nFields label="Opening hours" name="hours" value={store.hours} className="md:col-span-3" />
          </AdminForm>
        </Panel>
        <Panel title="Euro rate" text={`Prices are kept in lei. Euro amounts are worked out with this rate${commerce.eur_rate_date ? `, last changed ${formatDate(commerce.eur_rate_date, "en")}` : ""}.`}>
          <div className="flex flex-wrap items-end gap-x-6 gap-y-4">
            <AdminForm key={commerce.eur_rate} action={saveRate} className="flex flex-wrap items-end gap-3"><Num label="Lei for 1 euro" name="eur_rate" required defaultValue={commerce.eur_rate} className="w-40" /></AdminForm>
            <ActionButton action={fetchRate}>Take today&apos;s rate from the National Bank</ActionButton>
          </div>
        </Panel>
        <Panel title="Payment methods" id="payments">
          <AdminForm action={savePayments} className="grid gap-4 md:grid-cols-2">
            <Check label="Cash on delivery" name="cod_enabled" defaultChecked={commerce.cod_enabled} hint="Also depends on the delivery zone." />
            <Num label="Cash on delivery up to, MDL" name="cod_max_mdl" defaultValue={commerce.cod_max_mdl ?? ""} hint="Empty means no limit. Ask your courier what they accept." />
            <Check label="Pickup in Chișinău, paid there" name="pickup_enabled" defaultChecked={commerce.pickup_enabled} />
            <Check label="Bank transfer" name="bank_transfer_enabled" defaultChecked={commerce.bank_transfer_enabled} hint="Needs the bank details below." />
            <Check label="Card through maib" name="maib_enabled" defaultChecked={commerce.maib_enabled} hint={maibReady ? "The keys are set on the server." : "Customers see it only once the maib keys are set on the server."} />
          </AdminForm>
        </Panel>
        <Panel title="Bank details" id="bank" text="Shown only to customers whose order is paid by transfer.">
          <AdminForm action={saveBank} className="grid gap-5 md:grid-cols-2">
            <Text label="Beneficiary" name="beneficiary" defaultValue={bank.beneficiary} />
            <Text label="IBAN" name="iban" defaultValue={bank.iban} placeholder="MD…" />
            <Text label="Bank" name="bank" defaultValue={bank.bank} />
            <Text label="BIC" name="bic" maxLength={11} defaultValue={bank.bic} />
          </AdminForm>
        </Panel>
        <section id="zones">
          <h2 className="mt-7 mb-1 text-3xl">Delivery zones</h2>
          <p className="mb-4 text-mist">The cart, the checkout and the calculator on the delivery page all use these.</p>
          <div className="grid gap-3">
            {zones.map((z) => <Disclosure key={z.id} summary={<><span className="font-medium">{name(z.name)}</span>{!z.is_active && <Tag>Off</Tag>}<span className="ml-auto text-sm text-fog">{formatMdl(Number(z.base_price), "en")}, {z.regions.length} districts</span></>}><ZoneForm z={z} /></Disclosure>)}
            <Disclosure summary={<span className="text-mist">New zone</span>}><ZoneForm key={zones.length} /></Disclosure>
          </div>
        </section>
        {isAdmin && (
          <Panel title="Sample data" id="demo" text="The shop came with sample products so you can try everything. Their models and photos are real; prices and stock are examples.">
            <div className="grid gap-8 lg:grid-cols-2">
              <AdminForm action={saveDemoMode} className="grid content-start gap-4">
                <Check label="Show the sample shop notice" name="demo_mode" defaultChecked={commerce.demo_mode} hint="The line at the top of every page." />
                <Check label="Let visitors order sample products" name="demo_checkout" defaultChecked={commerce.demo_checkout} hint="Such orders say that nothing will be delivered." />
              </AdminForm>
              <AdminForm action={removeDemo} submit="Remove sample data" done="Removed" className="grid content-start gap-4 rounded-md border border-signal/50 p-4">
                <p>Deletes every sample product, order and code for good. Your own products and orders stay.</p>
                <Text label="Type REMOVE to confirm" name="confirm" autoComplete="off" required />
              </AdminForm>
            </div>
          </Panel>
        )}
      </div>
    </>
  );
}
