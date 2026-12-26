import { z } from "zod";
import type { I18nText } from "@/i18n/config";

export const cartItemsSchema = z
  .array(z.object({ variantId: z.uuid(), quantity: z.number().int().min(1).max(99) }))
  .max(50);
export type CartItem = z.infer<typeof cartItemsSchema>[number];

export type LineIssue = "unavailable" | "demo" | "out_of_stock" | "insufficient_stock";
export type CodeError = "not_found" | "not_started" | "expired" | "used_up" | "already_used" | "not_applicable" | "min_subtotal";

/** What quote_cart() in the database returns. */
export type Quote = {
  lines: {
    variant_id: string; product_id: string | null; slug: string | null; name: I18nText | null; variant_title: I18nText | null; image_url: string | null;
    unit_price: number | null; compare_at_price: number | null; quantity: number; stock: number; line_total: number | null; is_demo: boolean | null;
    issue: LineIssue | null;
  }[];
  subtotal: number;
  discount: { code: string; type: string | null; amount: number; min_subtotal: number | null; error: CodeError | null } | null;
  discount_total: number;
  shipping: {
    method: "courier" | "pickup"; price: number | null; error?: "no_zone"; zone?: I18nText; eta_min_days?: number; eta_max_days?: number;
    free_over?: number | null; cod_allowed?: boolean;
  } | null;
  shipping_total: number | null;
  total: number;
  has_demo: boolean;
  has_issue: boolean;
};

export type PaymentMethod = "cash_on_delivery" | "pay_at_pickup" | "bank_transfer" | "maib_card";

type Commerce = { cod_enabled: boolean; cod_max_mdl: number | null; bank_transfer_enabled: boolean; maib_enabled: boolean };

/** Same rules as place_order() in the database, which has the last word. */
export function paymentMethods(quote: Quote, commerce: Commerce, maibReady: boolean): PaymentMethod[] {
  const delivery = quote.shipping;
  if (!delivery || delivery.price === null) return [];
  const cash = commerce.cod_enabled && delivery.cod_allowed && (commerce.cod_max_mdl === null || quote.total <= commerce.cod_max_mdl);
  return [
    ...(delivery.method === "courier" && cash ? (["cash_on_delivery"] as const) : []),
    ...(delivery.method === "pickup" ? (["pay_at_pickup"] as const) : []),
    ...(commerce.maib_enabled && maibReady ? (["maib_card"] as const) : []),
    ...(commerce.bank_transfer_enabled ? (["bank_transfer"] as const) : []),
  ];
}
