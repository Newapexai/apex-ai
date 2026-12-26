import "server-only";
import type { I18nText } from "@/i18n/config";
import { mapStatus, maibReady, paymentInfo } from "./payments/maib";
import { serviceClient } from "./supabase/service";

const columns =
  "*, order_items (id, name, variant_title, image_url, unit_price, quantity, line_total, product_id), order_events (id, status, note, is_public, created_at), payments (provider_ref, status, method, created_at)";

/** An order by its secret link. The token has 192 random bits, so knowing it is the permission to see the order. */
export async function getOrderByToken(token: string) {
  if (!/^[0-9a-f]{48}$/.test(token)) return null;
  const load = () => serviceClient().from("orders").select(columns).eq("access_token", token).maybeSingle();
  let { data } = await load();
  if (!data) return null;

  // Coming back from the bank before its notification has arrived: ask the bank directly.
  const open = data.payments.filter((p) => p.provider_ref && p.status === "pending").sort((a, b) => b.created_at.localeCompare(a.created_at))[0];
  if (open && maibReady && (await refreshPayment(open.provider_ref!))) ({ data } = await load());
  return (
    data && {
      ...data,
      order_items: data.order_items.map((i) => ({ ...i, name: i.name as I18nText, variant_title: i.variant_title as I18nText | null })),
      order_events: data.order_events.filter((e) => e.is_public).sort((a, b) => a.id - b.id),
    }
  );
}
export type Order = NonNullable<Awaited<ReturnType<typeof getOrderByToken>>>;

/** Asks maib for the state of a payment and stores it. Returns true when something changed. */
export async function refreshPayment(payId: string): Promise<boolean> {
  try {
    const info = await paymentInfo(payId);
    const status = mapStatus(info.status);
    if (status === "pending") return false;
    const { data, error } = await serviceClient().rpc("settle_online_payment", { p_provider_ref: payId, p_status: status, p_amount: Number(info.amount), p_currency: info.currency });
    if (error) throw new Error(error.message);
    const result = data as { changed?: boolean; error?: string };
    if (result.error) throw new Error(result.error);
    return result.changed === true;
  } catch (error) {
    console.error(`maib payment ${payId}:`, error instanceof Error ? error.message : error);
    return false;
  }
}
