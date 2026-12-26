"use server";

import { updateTag } from "next/cache";
import { redirect } from "next/navigation";
import { z } from "zod";
import { locales, type Locale } from "@/i18n/config";
import { cartItemsSchema, type Quote } from "@/lib/cart-types";
import { emailReady, notifyShop, sendOrderEmail } from "@/lib/email";
import { formatMdl } from "@/lib/format";
import { maibReady, startPayment } from "@/lib/payments/maib";
import { isRegion } from "@/lib/regions";
import { clientIp, withinLimit } from "@/lib/request";
import { getUser } from "@/lib/session";
import { getSettings } from "@/lib/settings";
import { SITE_URL } from "@/lib/supabase/env";
import { serviceClient } from "@/lib/supabase/service";

const phone = z.string().trim().max(32).regex(/^\+?[\d\s().-]+$/).refine((v) => { const n = v.replace(/\D/g, "").length; return n >= 8 && n <= 15; });
const input = z
  .object({
    key: z.uuid(),
    locale: z.enum(locales),
    currency: z.enum(["MDL", "EUR"]),
    items: cartItemsSchema.min(1),
    code: z.string().trim().max(32).nullable(),
    expectedTotal: z.number().min(0),
    email: z.string().trim().toLowerCase().max(254).pipe(z.email()),
    phone,
    name: z.string().trim().min(3).max(120),
    delivery: z.enum(["courier", "pickup"]),
    region: z.string().max(40),
    city: z.string().trim().max(120),
    street: z.string().trim().max(200),
    postal: z.string().trim().max(12),
    note: z.string().trim().max(1000),
    payment: z.enum(["cash_on_delivery", "pay_at_pickup", "bank_transfer", "maib_card"]),
    terms: z.literal(true),
  })
  .superRefine((v, ctx) => {
    if (v.delivery !== "courier") return;
    if (!isRegion(v.region)) ctx.addIssue({ code: "custom", path: ["region"] });
    if (v.city.length < 2) ctx.addIssue({ code: "custom", path: ["city"] });
    if (v.street.length < 3) ctx.addIssue({ code: "custom", path: ["street"] });
  });

export type CheckoutInput = z.input<typeof input>;
export type CheckoutField = "email" | "phone" | "name" | "region" | "city" | "street" | "terms" | "payment";
export type CheckoutError =
  | "items_changed" | "price_changed" | "discount_invalid" | "no_shipping" | "payment_not_allowed" | "rate_limited" | "server";
export type CheckoutResult = { ok: true; url: string } | { ok: false; fields?: CheckoutField[]; error?: CheckoutError; quote?: Quote };

export async function placeOrder(raw: CheckoutInput): Promise<CheckoutResult> {
  const parsed = input.safeParse(raw);
  if (!parsed.success) {
    const known: string[] = ["email", "phone", "name", "region", "city", "street", "terms", "payment"];
    const fields = [...new Set(parsed.error.issues.map((i) => String(i.path[0])))].filter((f): f is CheckoutField => known.includes(f));
    return fields.length ? { ok: false, fields } : { ok: false, error: "server" };
  }
  const v = parsed.data;
  try {
    if (!(await withinLimit("order", 10, 900))) return { ok: false, error: "rate_limited" };
    const user = await getUser();
    const courier = v.delivery === "courier";
    const db = serviceClient();
    const { data, error } = await db.rpc("place_order", {
      p: {
        idempotency_key: v.key, user_id: user?.id ?? null, email: v.email, phone: v.phone, full_name: v.name, locale: v.locale, currency: v.currency,
        payment_method: v.payment, delivery_method: v.delivery, region: courier ? v.region : null, city: courier ? v.city : null, street: courier ? v.street : null,
        postal_code: courier ? v.postal : null, note: v.note, discount_code: v.code, expected_total: v.expectedTotal,
        items: v.items.map((i) => ({ variant_id: i.variantId, quantity: i.quantity })),
      },
    });
    if (error) throw new Error(error.message);
    const result = data as { id: string; number: string; token: string; repeated: boolean } | { error: CheckoutError; quote: Quote };
    if ("error" in result) return { ok: false, error: result.error, quote: result.quote };

    // Stock has changed for everybody.
    updateTag("catalog");
    const page = `/${v.locale}/order/${result.token}`;
    if (result.repeated) return { ok: true, url: `${page}?new=1` };

    const mailed = emailReady && (await sendOrderEmail(result.id, "placed"));
    await notifyShop(`New order ${result.number}`, `${v.name}, ${v.phone}\n${formatMdl(v.expectedTotal, "en")}, ${v.payment}\n${SITE_URL}/admin/orders/${result.id}`, v.email);
    const payUrl = v.payment === "maib_card" ? await openPayment(result.token) : null;
    return { ok: true, url: payUrl ?? `${page}?new=1${mailed ? "&mail=1" : ""}${v.payment === "maib_card" ? "&pay=failed" : ""}` };
  } catch (error) {
    console.error("placeOrder:", error instanceof Error ? error.message : error);
    return { ok: false, error: "server" };
  }
}

/** Creates a payment at the bank and returns the address of its page; null when that is not possible. */
async function openPayment(token: string): Promise<string | null> {
  if (!maibReady || !/^[0-9a-f]{48}$/.test(token)) return null;
  const db = serviceClient();
  const { data: order } = await db.from("orders").select("*").eq("access_token", token).maybeSingle();
  const payable = order && !order.is_demo && !["cancelled", "returned"].includes(order.status) && !["paid", "refunded"].includes(order.payment_status);
  if (!payable || order.payment_method !== "maib_card") return null;
  const { commerce } = await getSettings();
  if (!commerce.maib_enabled) return null;
  const page = `${SITE_URL}/${order.locale}/order/${token}`;
  try {
    const { payId, payUrl } = await startPayment({
      number: order.number, amount: Number(order.total), locale: order.locale as Locale, name: order.full_name, email: order.email, phone: order.phone, ip: await clientIp(),
      callbackUrl: `${SITE_URL}/api/payments/maib/callback`, okUrl: `${page}?new=1`, failUrl: `${page}?pay=failed`,
    });
    const { error } = await db.from("payments").insert({ order_id: order.id, method: "maib_card", status: "pending", amount: order.total, provider_ref: payId });
    if (error) throw new Error(error.message);
    await db.from("orders").update({ payment_status: "pending" }).eq("id", order.id);
    return payUrl;
  } catch (error) {
    console.error("openPayment:", error instanceof Error ? error.message : error);
    return null;
  }
}

export async function payOrder(token: string, locale: Locale): Promise<void> {
  const url = (await withinLimit("pay", 10, 900)) ? await openPayment(token) : null;
  redirect(url ?? `/${locale}/order/${/^[0-9a-f]{48}$/.test(token) ? token : ""}?pay=failed`);
}

export type TrackState = { error?: "not_found" | "rate_limited" };
export async function trackOrder(locale: Locale, _: TrackState, form: FormData): Promise<TrackState> {
  const number = String(form.get("number") ?? "").trim().toUpperCase().slice(0, 20);
  const email = String(form.get("email") ?? "").trim().toLowerCase().slice(0, 254);
  if (!(await withinLimit("track", 10, 600))) return { error: "rate_limited" };
  const { data } = await serviceClient().from("orders").select("access_token, email").eq("number", number).maybeSingle();
  if (!data || data.email.toLowerCase() !== email) return { error: "not_found" };
  redirect(`/${locale}/order/${data.access_token}`);
}
