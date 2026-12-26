"use client";

import { Pencil, Plus, Star, Trash2 } from "lucide-react";
import { useActionState, useEffect, useId, useRef, useState } from "react";
import type { SavedAddress } from "@/components/cart/checkout-form";
import { ActionForm } from "@/components/ui/action-form";
import { Field } from "@/components/ui/field";
import { Submit } from "@/components/ui/submit";
import { useI18n } from "@/i18n/client";
import { localeNames, locales } from "@/i18n/config";
import { deleteAddress, type FormState, saveAddress, submitReview, updateProfile } from "@/lib/actions/account";

const start: FormState = {};

export function ProfileForm({ profile }: { profile: { full_name: string; phone: string; locale: string; email: string } }) {
  const { t } = useI18n();
  const [state, action] = useActionState(updateProfile, start);
  const id = useId();
  return (
    <ActionForm action={action} className="grid max-w-2xl gap-5 sm:grid-cols-2">
      <Field label={t.checkout.email} name="email" type="email" value={profile.email} readOnly disabled />
      <Field label={t.checkout.name} name="full_name" autoComplete="name" required minLength={2} defaultValue={profile.full_name} />
      <Field label={t.checkout.phone} name="phone" type="tel" autoComplete="tel" defaultValue={profile.phone} />
      <div>
        <label htmlFor={id} className="label">{t.account.language}</label>
        <select id={id} name="locale" className="field" defaultValue={profile.locale}>{locales.map((l) => <option key={l} value={l}>{localeNames[l]}</option>)}</select>
      </div>
      <div className="flex items-center gap-4 sm:col-span-2">
        <Submit>{t.account.save}</Submit>
        <p role="status" className={`text-sm ${state.error ? "text-signal" : "text-ok"}`}>{state.ok ? t.account.saved : state.error ? t.auth.errors[state.error === "server" ? "server" : "invalid"] : ""}</p>
      </div>
    </ActionForm>
  );
}

export function Addresses({ addresses, regions }: { addresses: SavedAddress[]; regions: { value: string; label: string }[] }) {
  const { t } = useI18n();
  const a = t.account;
  const [editing, setEditing] = useState<string | null>(null);
  return (
    <div className="space-y-4">
      {addresses.length === 0 && editing === null && <p className="text-mist">{a.noAddresses}</p>}
      <ul className="grid gap-4 md:grid-cols-2">
        {addresses.map((address) => (
          <li key={address.id} className={`rounded-lg border border-line p-5 ${editing === address.id ? "md:col-span-2" : ""}`}>
            {editing === address.id ? <AddressForm address={address} regions={regions} onClose={() => setEditing(null)} /> : (
              <>
                <p className="font-medium">{address.full_name}{address.is_default && <span className="ml-3 rounded-sm bg-steel px-2 py-1 text-xs">{a.default}</span>}</p>
                <p className="mt-1 text-mist">{address.street}, {address.city}, {regions.find((r) => r.value === address.region)?.label}{address.postal_code && `, ${address.postal_code}`}</p>
                <p className="text-mist">{address.phone}</p>
                <div className="mt-3 -ml-2 flex gap-2">
                  <button type="button" onClick={() => setEditing(address.id)} className="inline-flex min-h-11 items-center gap-2 px-2 text-sm hover:underline"><Pencil className="size-4" aria-hidden />{a.edit}</button>
                  <form action={deleteAddress.bind(null, address.id)}><Submit className="inline-flex min-h-11 items-center gap-2 px-2 text-sm text-mist hover:text-white"><Trash2 className="size-4" aria-hidden />{a.delete}</Submit></form>
                </div>
              </>
            )}
          </li>
        ))}
      </ul>
      {editing === "new" ? <div className="rounded-lg border border-line p-5"><AddressForm regions={regions} onClose={() => setEditing(null)} /></div>
        : <button type="button" className="btn btn-ghost" onClick={() => setEditing("new")}><Plus className="size-4" aria-hidden />{a.addAddress}</button>}
    </div>
  );
}

function AddressForm({ address, regions, onClose }: { address?: SavedAddress; regions: { value: string; label: string }[]; onClose: () => void }) {
  const { t } = useI18n();
  const c = t.checkout;
  const [state, action] = useActionState(saveAddress, start);
  const id = useId();
  const close = useRef(onClose);
  useEffect(() => { if (state.ok) close.current(); }, [state]);
  return (
    <ActionForm action={action} className="grid gap-5 sm:grid-cols-2">
      <h3 className="text-2xl sm:col-span-2">{address ? t.account.editAddress : t.account.addAddress}</h3>
      <input type="hidden" name="id" value={address?.id ?? ""} />
      <Field label={c.name} name="full_name" autoComplete="name" required minLength={2} defaultValue={address?.full_name} />
      <Field label={c.phone} name="phone" type="tel" autoComplete="tel" required defaultValue={address?.phone} />
      <div>
        <label htmlFor={id} className="label">{c.region}</label>
        <select id={id} name="region" required className="field" defaultValue={address?.region ?? ""}><option value="" disabled>{t.cart.chooseRegion}</option>{regions.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}</select>
      </div>
      <Field label={c.city} name="city" autoComplete="address-level2" required minLength={2} defaultValue={address?.city} />
      <Field label={c.street} name="street" autoComplete="street-address" required minLength={3} defaultValue={address?.street} />
      <Field label={c.postal} name="postal_code" autoComplete="postal-code" maxLength={12} defaultValue={address?.postal_code} />
      <label className="flex items-center gap-3 sm:col-span-2"><input type="checkbox" name="is_default" className="check" defaultChecked={address?.is_default} />{t.account.makeDefault}</label>
      {state.error && <p role="alert" className="text-sm text-signal sm:col-span-2">{t.auth.errors[state.error === "server" ? "server" : "invalid"]}</p>}
      <div className="flex gap-3 sm:col-span-2"><Submit>{t.account.save}</Submit><button type="button" className="btn btn-quiet" onClick={onClose}>{t.account.cancel}</button></div>
    </ActionForm>
  );
}

export function ReviewForm({ productId, name }: { productId: string; name: string }) {
  const { t } = useI18n();
  const r = t.reviews;
  const [state, action] = useActionState(submitReview.bind(null, productId), start);
  const [open, setOpen] = useState(false);
  const [rating, setRating] = useState(0);
  if (!open) return <button type="button" className="btn btn-ghost" onClick={() => setOpen(true)}>{r.write}<span className="sr-only">: {name}</span></button>;
  return (
    <ActionForm action={action} className="mt-4 max-w-xl basis-full space-y-5">
      <fieldset>
        <legend className="label">{r.rating}</legend>
        <div className="flex">
          {[1, 2, 3, 4, 5].map((n) => (
            <label key={n} className="grid size-11 cursor-pointer place-items-center rounded-md has-focus-visible:outline-2 has-focus-visible:outline-white">
              <input type="radio" name="rating" value={n} required className="sr-only" checked={rating === n} onChange={() => setRating(n)} aria-label={r.average.replace("{n}", String(n))} />
              <Star className={`size-7 transition-colors ${n <= rating ? "fill-white text-white" : "text-line-strong"}`} aria-hidden />
            </label>
          ))}
        </div>
      </fieldset>
      <Field label={r.headline} name="title" maxLength={120} />
      <Field label={r.body} name="body" multiline required minLength={10} maxLength={4000} />
      {state.error && <p role="alert" className="text-sm text-signal">{state.error === "server" ? t.auth.errors.server : r.errors[state.error]}</p>}
      <div className="flex gap-3"><Submit>{r.submit}</Submit><button type="button" className="btn btn-quiet" onClick={() => setOpen(false)}>{t.account.cancel}</button></div>
    </ActionForm>
  );
}
