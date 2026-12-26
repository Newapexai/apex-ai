import { fill, type Locale, pick } from "@/i18n/config";
import type { Dictionary } from "@/i18n";
import { formatNumber } from "@/lib/format";
import type { Product, Specs } from "./types";

export type SpecKey =
  | "motor_power" | "peak_power" | "motor_layout" | "battery" | "range" | "speed" | "charge" | "suspension" | "brakes" | "tire"
  | "weight" | "max_load" | "water" | "foldable" | "removable_battery";

export type SpecRow = {
  key: string;
  label: string;
  /** null = not published by the maker. */
  value: string | null;
  /** For the comparison: the number behind the text and which direction is better. */
  score?: number | null;
  better?: "high" | "low";
};

const text = (value: number | null, unit: string, locale: Locale) => (value === null ? null : `${formatNumber(value, locale)}\u00a0${unit}`);

export function batteryText(specs: Specs, locale: Locale, u: Dictionary["specs"]["units"]): string | null {
  const parts = [text(specs.batteryV, u.v, locale), text(specs.batteryAh, u.ah, locale)].filter(Boolean).join(" ");
  const wh = text(specs.batteryWh, u.wh, locale);
  return wh ? (parts ? `${wh} (${parts})` : wh) : parts || null;
}

export function specRow(key: SpecKey, specs: Specs, locale: Locale, t: Dictionary): SpecRow {
  const s = t.specs;
  const u = s.units;
  const yesNo = (value: boolean | null) => (value === null ? null : value ? s.yes : s.no);
  switch (key) {
    case "motor_power": return { key, label: s.motor_power, value: text(specs.motorPower, u.w, locale), score: specs.motorPower, better: "high" };
    case "peak_power": return { key, label: s.peak_power, value: text(specs.peakPower, u.w, locale), score: specs.peakPower, better: "high" };
    case "motor_layout": return { key, label: s.motor_layout, value: specs.motorLayout && s.layouts[specs.motorLayout] };
    case "battery": return { key, label: s.battery, value: batteryText(specs, locale, u), score: specs.batteryWh, better: "high" };
    case "range": return { key, label: s.range, value: text(specs.range, u.km, locale), score: specs.range, better: "high" };
    case "speed": return { key, label: s.speed, value: text(specs.speed, u.kmh, locale), score: specs.speed, better: "high" };
    case "charge": return {
      key, label: s.charge, value: specs.charge === null ? null : fill(s.hours, { n: formatNumber(specs.charge, locale) }), score: specs.charge, better: "low",
    };
    case "suspension": return { key, label: s.suspension, value: specs.suspension && s.suspensions[specs.suspension] };
    case "brakes": return { key, label: s.brakes, value: specs.brakes.map((b) => s.brakeKinds[b]).join(", ") || null };
    case "tire": return { key, label: s.tire, value: specs.tire === null ? null : `${formatNumber(specs.tire, locale)}″` };
    case "weight": return { key, label: s.weight, value: text(specs.weight, u.kg, locale), score: specs.weight, better: "low" };
    case "max_load": return { key, label: s.max_load, value: text(specs.maxLoad, u.kg, locale), score: specs.maxLoad, better: "high" };
    case "water": return { key, label: s.water, value: specs.water };
    case "foldable": return { key, label: s.foldable, value: yesNo(specs.foldable) };
    case "removable_battery": return { key, label: s.removable_battery, value: yesNo(specs.removable) };
  }
}

export const vehicleSpecKeys: SpecKey[] = [
  "motor_power", "peak_power", "motor_layout", "battery", "range", "speed", "charge", "suspension", "brakes", "tire", "weight", "max_load",
  "water", "foldable", "removable_battery",
];

/** All rows for a vehicle's page. An extra row with the same name replaces an unpublished one ("Brakes: disc front and rear"). */
export function vehicleSpecs(product: Product, locale: Locale, t: Dictionary): SpecRow[] {
  const extra = product.extraSpecs.map((e, i) => ({ key: `extra-${i}`, label: pick(e.label, locale), value: pick(e.value, locale) }));
  const rows = vehicleSpecKeys.map((key) => {
    const row = specRow(key, product.specs, locale, t);
    const replacement = row.value === null ? extra.find((e) => e.label === row.label) : undefined;
    return replacement ? { ...row, value: replacement.value } : row;
  });
  return [...rows, ...extra.filter((e) => !rows.some((r) => r.label === e.label))];
}

/** The three or four figures that decide, for cards and the head of the product page. */
export function keySpecs(specs: Specs, locale: Locale, t: Dictionary): { label: string; value: string; unit: string }[] {
  const { short, units } = t.specs;
  const strongest = Math.max(specs.motorPower ?? 0, specs.peakPower ?? 0);
  const item = (label: string, value: number | null, unit: string) => (value ? [{ label, value: formatNumber(value, locale), unit }] : []);
  return [
    ...item(short.range, specs.range, units.km),
    ...item(short.speed, specs.speed, units.kmh),
    ...(strongest >= 3000 ? item(short.motor, strongest / 1000, units.kw) : item(short.motor, strongest || null, units.w)),
    ...item(short.weight, specs.weight, units.kg),
  ];
}
