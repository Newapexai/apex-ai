import type { I18nText } from "@/i18n/config";

export type Zone = {
  id: string;
  name: I18nText;
  regions: string[];
  basePrice: number;
  includedKg: number;
  pricePerExtraKg: number;
  freeOver: number | null;
  etaMin: number;
  etaMax: number;
  codAllowed: boolean;
};

export const zoneFor = (zones: Zone[], region: string) => zones.find((zone) => zone.regions.includes(region)) ?? null;

/** Preview for the delivery page. The cart and the order use quote_cart() in the database; a test keeps both equal. */
export function shippingPrice(zone: Zone, weightKg: number, subtotal: number): number {
  if (zone.freeOver !== null && subtotal >= zone.freeOver) return 0;
  const extraKg = Math.max(Math.ceil(weightKg - zone.includedKg), 0);
  return Math.round((zone.basePrice + extraKg * zone.pricePerExtraKg) * 100) / 100;
}
