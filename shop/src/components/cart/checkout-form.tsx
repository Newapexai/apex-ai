"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { Empty } from "@/components/ui/page-head";
import { Field } from "@/components/ui/field";
import { Money } from "@/components/ui/price";
import { Rich } from "@/components/ui/rich";
import { useI18n } from "@/i18n/client";
import { fill, pick } from "@/i18n/config";
import { type CheckoutError, type CheckoutField, type CheckoutInput, placeOrder } from "@/lib/actions/checkout";
import { paymentMethods, type PaymentMethod } from "@/lib/cart-types";
import { cart, useCart, useDiscountCode, useMounted, useRegion } from "@/lib/client/store";
import { useQuote } from "@/lib/client/use-quote";
import { formatMdl } from "@/lib/format";
import type { Settings } from "@/lib/settings-schema";
import { DiscountCode } from "./discount-code";
import { LinePhoto } from "./line-photo";
import { Totals } from "./totals";

export type SavedAddress = { id: string; full_name: string; phone: string; region: string; city: string; street: string; postal_code: string; is_default: boolean };
type Props = {
  regions: { value: string; label: string }[];
  commerce: Settings["commerce"];
  pickupAddress: string;
  maibReady: boolean;
  customer: { email: string; name: string; phone: string; addresses: SavedAddress[] } | null;
};

const choice = "flex min-h-16 cursor-pointer items-start gap-3 rounded-md border border-line-strong p-4 transition-colors hover:border-fog has-checked:border-white has-checked:bg-white/5";

export function CheckoutForm({ regions, commerce, pickupAddress, maibReady, customer }: Props) {
  const { t, locale, eurRate } = useI18n();
  const c = t.checkout;
  const router = useRouter();
  const mounted = useMounted();
  const items = useCart();
  const code = useDiscountCode();
  const region = useRegion();
  const saved = customer?.addresses ?? [];
  const [addressId, setAddressId] = useState(saved.find((a) => a.is_default)?.id ?? saved[0]?.id ?? "");
  const address = saved.find((a) => a.id === addressId);
  const [delivery, setDelivery] = useState<"courier" | "pickup">("courier");
  const [payment, setPayment] = useState<PaymentMethod | "">("");
  const [errors, setErrors] = useState<Partial<Record<CheckoutField, true>>>({});
  const [problem, setProblem] = useState<CheckoutError | "">("");
  const [sending, setSending] = useState(false);
  const [done, setDone] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  const id = useId();
  // The page keeps its state while hidden; the next order must not find it in "sending".
  useLayoutEffect(() => () => { setDone(false); setSending(false); }, []);
  const attempt = useRef({ fingerprint: "", key: "" });
  const { quote, status, replace, retry } = useQuote({ items, delivery, region, code });

  // The region is shared with the cart; a saved address brings its own.
  const addressRegion = address?.region;
  useEffect(() => { if (addressRegion) cart.setRegion(addressRegion); }, [addressRegion]);

  const methods = quote ? paymentMethods(quote, commerce, maibReady) : [];
  const chosen = payment && methods.includes(payment) ? payment : methods.length === 1 ? methods[0] : "";
  const error = (field: CheckoutField) => (errors[field] ? c.errors[field] : undefined);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!quote || sending) return;
    const data = new FormData(event.currentTarget);
    const text = (name: string) => String(data.get(name) ?? "").trim();
    const payload: Omit<CheckoutInput, "key"> = {
      locale, items, code: code || null, expectedTotal: Number(quote.total), currency: document.documentElement.dataset.currency === "EUR" ? "EUR" : "MDL",
      email: text("email"), phone: text("phone"), name: text("name"), delivery, region: delivery === "courier" ? region : "", city: text("city"), street: text("street"), postal: text("postal"), note: text("note"),
      payment: (chosen || "") as PaymentMethod, terms: (data.get("terms") === "on") as true,
    };
    // The same order sent twice (double click, lost connection) keeps its key, so it is stored once.
    const fingerprint = JSON.stringify(payload);
    if (attempt.current.fingerprint !== fingerprint) attempt.current = { fingerprint, key: crypto.randomUUID() };
    setSending(true);
    setProblem("");
    setErrors({});
    try {
      const result = await placeOrder({ ...payload, key: attempt.current.key });
      if (result.ok) {
        setDone(true);
        cart.clear();
        if (result.url.startsWith("http")) window.location.assign(result.url);
        else router.replace(result.url);
        return;
      }
      if (result.quote) replace(result.quote);
      if (result.error) setProblem(result.error);
      if (result.fields) {
        setErrors(Object.fromEntries(result.fields.map((f) => [f, true])));
        requestAnimationFrame(() => form.current?.querySelector<HTMLElement>("[aria-invalid=true]")?.focus());
      }
    } catch {
      setProblem("server");
    }
    setSending(false);
  }

  if (!mounted || done) return <p role="status" className="border-t border-line py-14 text-mist">{done ? `${c.placing}…` : ""}</p>;
  if (!items.length) return <Empty title={t.cart.empty}><Link href={`/${locale}/shop`} className="btn btn-primary">{t.cart.browse}</Link></Empty>;

  const heading = "mb-5 text-3xl";
  return (
    <form ref={form} onSubmit={submit} noValidate className="grid items-start gap-12 lg:grid-cols-[minmax(0,1fr)_24rem] lg:gap-16">
      <div className="space-y-12 border-t border-line pt-8">
        <section aria-labelledby={`${id}-contact`}>
          <h2 id={`${id}-contact`} className={heading}>{c.contact}</h2>
          <p className="-mt-2 mb-5 text-[0.9375rem] text-mist">
            {customer ? fill(c.signedIn, { email: customer.email }) : <>{c.haveAccount} <Link className="link text-white" href={`/${locale}/login?next=/checkout`}>{c.login}</Link>. {c.guest}</>}
          </p>
          <div className="grid gap-5 sm:grid-cols-2">
            <Field key={`name-${addressId}`} label={c.name} name="name" autoComplete="name" required defaultValue={address?.full_name || customer?.name} error={error("name")} className="sm:col-span-2" />
            <Field label={c.email} name="email" type="email" autoComplete="email" inputMode="email" required defaultValue={customer?.email} error={error("email")} hint={c.emailHint} />
            <Field key={`phone-${addressId}`} label={c.phone} name="phone" type="tel" autoComplete="tel" inputMode="tel" required placeholder="069 123 456" defaultValue={address?.phone || customer?.phone} error={error("phone")} hint={c.phoneHint} />
          </div>
        </section>

        <section aria-labelledby={`${id}-delivery`}>
          <h2 id={`${id}-delivery`} className={heading}>{c.delivery}</h2>
          <div role="radiogroup" aria-labelledby={`${id}-delivery`} className="grid gap-3 sm:grid-cols-2">
            {(["courier", ...(commerce.pickup_enabled ? (["pickup"] as const) : [])] as const).map((option) => (
              <label key={option} className={choice}>
                <input type="radio" name="delivery" value={option} checked={delivery === option} onChange={() => setDelivery(option)} className="radio mt-0.5" />
                <span><span className="block font-medium">{option === "courier" ? c.courier : c.pickup}</span><span className="block text-sm text-mist">{option === "courier" ? c.courierText : pickupAddress ? `${pickupAddress}. ${c.pickupText}` : c.pickupText}</span></span>
              </label>
            ))}
          </div>
          {delivery === "courier" && (
            <div className="mt-6 grid gap-5 sm:grid-cols-2">
              {saved.length > 0 && (
                <div className="sm:col-span-2">
                  <label htmlFor={`${id}-saved`} className="label">{c.savedAddress}</label>
                  <select id={`${id}-saved`} className="field" value={addressId} onChange={(event) => setAddressId(event.target.value)}>
                    {saved.map((a) => <option key={a.id} value={a.id}>{[a.city, a.street, a.full_name].join(", ")}</option>)}
                    <option value="">{c.newAddress}</option>
                  </select>
                </div>
              )}
              <div>
                <label htmlFor={`${id}-region`} className="label">{c.region}</label>
                <select id={`${id}-region`} className="field" value={region} onChange={(event) => cart.setRegion(event.target.value)} aria-invalid={errors.region || undefined} aria-describedby={errors.region || quote?.shipping?.error ? `${id}-region-error` : undefined} autoComplete="address-level1">
                  <option value="">{t.cart.chooseRegion}</option>
                  {regions.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
                </select>
                {errors.region ? <p id={`${id}-region-error`} className="mt-1.5 text-sm text-signal">{c.errors.region}</p> : quote?.shipping?.error && <p id={`${id}-region-error`} role="alert" className="mt-1.5 text-sm text-warn">{t.cart.noZone}</p>}
              </div>
              <Field key={`city-${addressId}`} label={c.city} name="city" autoComplete="address-level2" required defaultValue={address?.city} error={error("city")} />
              <Field key={`street-${addressId}`} label={c.street} name="street" autoComplete="street-address" required defaultValue={address?.street} error={error("street")} className="sm:col-span-2" />
              <Field key={`postal-${addressId}`} label={c.postal} name="postal" autoComplete="postal-code" defaultValue={address?.postal_code} maxLength={12} />
            </div>
          )}
          <Field label={c.note} name="note" multiline maxLength={1000} className="mt-6" />
        </section>

        <section aria-labelledby={`${id}-payment`}>
          <h2 id={`${id}-payment`} className={heading}>{c.payment}</h2>
          {methods.length > 0 ? (
            <div role="radiogroup" aria-labelledby={`${id}-payment`} aria-describedby={errors.payment ? `${id}-payment-error` : undefined} className="grid gap-3">
              {methods.map((option, i) => (
                <label key={option} className={choice}>
                  <input type="radio" name="payment" value={option} checked={chosen === option} onChange={() => setPayment(option)} aria-invalid={(errors.payment && i === 0) || undefined} className="radio mt-0.5" />
                  <span><span className="block font-medium">{c.methods[option]}</span><span className="block text-sm text-mist">{c.methodText[option]}</span></span>
                </label>
              ))}
            </div>
          ) : (
            <p className="text-mist">{quote?.shipping && quote.shipping.price !== null ? c.noPayment : c.chooseDelivery}</p>
          )}
          {errors.payment && methods.length > 0 && <p id={`${id}-payment-error`} className="mt-2 text-sm text-signal">{c.errors.payment}</p>}
          {delivery === "courier" && commerce.cod_enabled && commerce.cod_max_mdl !== null && !methods.includes("cash_on_delivery") && <p className="mt-3 text-sm text-fog">{fill(c.codLimit, { max: formatMdl(commerce.cod_max_mdl, locale) })}</p>}
        </section>
      </div>

      <section aria-labelledby={`${id}-review`} className="space-y-6 rounded-lg border border-line bg-coal p-5 sm:p-6 lg:sticky lg:top-28">
        <h2 id={`${id}-review`} className="text-3xl">{c.review}</h2>
        {quote ? (
          <>
            <ul className="space-y-4">
              {quote.lines.map((line) => (
                <li key={line.variant_id} className="flex gap-3">
                  <LinePhoto src={line.image_url} className="size-14" />
                  <div className="min-w-0 flex-1 text-[0.9375rem]">
                    <p className="font-medium">{pick(line.name, locale)}{line.quantity > 1 && ` × ${line.quantity}`}</p>
                    {line.variant_title && <p className="text-sm text-mist">{pick(line.variant_title, locale)}</p>}
                    {line.issue && <p className="text-sm text-signal">{fill(t.cart.issues[line.issue], { n: line.stock })} <Link href={`/${locale}/cart`} className="link">{t.cart.title}</Link></p>}
                  </div>
                  {line.line_total !== null && <p className="text-[0.9375rem]"><Money value={Number(line.line_total)} rate={eurRate} locale={locale} /></p>}
                </li>
              ))}
            </ul>
            <DiscountCode quote={quote} />
            <Totals quote={quote} busy={status === "loading"} />
          </>
        ) : status === "failed" ? <p role="alert" className="text-signal">{t.cart.failed} <button type="button" className="link" onClick={retry}>{t.cart.retry}</button></p> : <p role="status" className="text-mist">{t.cart.loading}…</p>}
        {quote?.has_demo && <p className="rounded-md bg-slate p-3 text-sm text-mist">{t.demo.order}</p>}
        <div>
          <label className="flex items-start gap-3 text-sm">
            <input type="checkbox" name="terms" className="check" aria-invalid={errors.terms || undefined} aria-describedby={errors.terms ? `${id}-terms-error` : undefined} />
            <span><Rich text={c.terms} terms={<a href={`/${locale}/terms`} target="_blank" className="link">{c.termsLink}</a>} privacy={<a href={`/${locale}/privacy`} target="_blank" className="link">{c.privacyLink}</a>} /></span>
          </label>
          {errors.terms && <p id={`${id}-terms-error`} className="mt-1.5 text-sm text-signal">{c.errors.terms}</p>}
        </div>
        {problem && <p role="alert" className="rounded-md border border-signal p-3 text-sm">{c.errors[problem]}</p>}
        <button type="submit" disabled={sending || !quote || quote.has_issue || status === "loading"} className="btn btn-primary min-h-13 w-full text-base">
          {sending ? `${c.placing}…` : quote?.has_demo ? c.placeDemo : chosen === "maib_card" ? c.payCard : c.place}
        </button>
      </section>
    </form>
  );
}
