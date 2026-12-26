import { searchProducts } from "./search";
import { type Brake, isVehicle, type Product, strongestPower, type Suspension } from "./types";

export const sorts = ["recommended", "price_asc", "price_desc", "range", "power", "weight", "rating", "newest"] as const;
export type Sort = (typeof sorts)[number];

export type Filters = {
  q: string;
  brands: string[];
  minPrice: number | null;
  maxPrice: number | null;
  minRange: number | null;
  minPower: number | null;
  minSpeed: number | null;
  maxWeight: number | null;
  suspension: Suspension[];
  brakes: Brake[];
  foldable: boolean;
  removable: boolean;
  dualMotor: boolean;
  inStock: boolean;
  onSale: boolean;
  sort: Sort;
};

export const noFilters: Filters = {
  q: "", brands: [], minPrice: null, maxPrice: null, minRange: null, minPower: null, minSpeed: null, maxWeight: null,
  suspension: [], brakes: [], foldable: false, removable: false, dualMotor: false, inStock: false, onSale: false, sort: "recommended",
};

/** Address-bar names. Prices are always in MDL, so a shared link means the same for everybody. */
const names = {
  q: "q", brands: "brand", minPrice: "min", maxPrice: "max", minRange: "range", minPower: "power", minSpeed: "speed", maxWeight: "weight",
  suspension: "suspension", brakes: "brakes", foldable: "fold", removable: "battery", dualMotor: "dual", inStock: "stock", onSale: "sale", sort: "sort",
} as const satisfies Record<keyof Filters, string>;

const suspensions: Suspension[] = ["front", "rear", "dual"];
const brakeKinds: Brake[] = ["hydraulic_disc", "mechanical_disc", "drum", "electronic", "rim"];

export type SearchParams = Record<string, string | string[] | undefined>;

export function parseFilters(params: SearchParams): Filters {
  const text = (key: keyof Filters) => {
    const value = params[names[key]];
    return (Array.isArray(value) ? value[0] : value) ?? "";
  };
  const list = (key: keyof Filters) => text(key).split(",").map((v) => v.trim()).filter(Boolean).slice(0, 20);
  const number = (key: keyof Filters) => {
    const value = Number(text(key));
    return text(key) !== "" && Number.isFinite(value) && value >= 0 ? Math.min(value, 10_000_000) : null;
  };
  const flag = (key: keyof Filters) => text(key) === "1";
  const sort = text("sort");
  return {
    q: text("q").trim().slice(0, 80),
    brands: list("brands"),
    minPrice: number("minPrice"), maxPrice: number("maxPrice"), minRange: number("minRange"), minPower: number("minPower"),
    minSpeed: number("minSpeed"), maxWeight: number("maxWeight"),
    suspension: list("suspension").filter((v): v is Suspension => (suspensions as string[]).includes(v)),
    brakes: list("brakes").filter((v): v is Brake => (brakeKinds as string[]).includes(v)),
    foldable: flag("foldable"), removable: flag("removable"), dualMotor: flag("dualMotor"), inStock: flag("inStock"), onSale: flag("onSale"),
    sort: (sorts as readonly string[]).includes(sort) ? (sort as Sort) : "recommended",
  };
}

export function toSearchParams(filters: Filters): string {
  const params = new URLSearchParams();
  for (const key of Object.keys(names) as (keyof Filters)[]) {
    const value = filters[key];
    if (key === "sort" ? value === "recommended" : value === null || value === false || value === "" || (Array.isArray(value) && !value.length)) continue;
    params.set(names[key], value === true ? "1" : Array.isArray(value) ? value.join(",") : String(value));
  }
  return params.toString().replaceAll("%2C", ",");
}

type FilterKey = Exclude<keyof Filters, "q" | "sort">;

/** A vehicle whose maker has not published a value does not pass a filter on that value. */
const tests: { [K in FilterKey]: (product: Product, filters: Filters) => boolean } = {
  brands: (p, f) => !f.brands.length || f.brands.includes(p.brand?.slug ?? ""),
  minPrice: (p, f) => f.minPrice === null || p.price >= f.minPrice,
  maxPrice: (p, f) => f.maxPrice === null || p.price <= f.maxPrice,
  minRange: (p, f) => f.minRange === null || (p.specs.range ?? -1) >= f.minRange,
  minPower: (p, f) => f.minPower === null || (strongestPower(p.specs) ?? -1) >= f.minPower,
  minSpeed: (p, f) => f.minSpeed === null || (p.specs.speed ?? -1) >= f.minSpeed,
  maxWeight: (p, f) => f.maxWeight === null || (p.specs.weight !== null && p.specs.weight <= f.maxWeight),
  suspension: (p, f) => !f.suspension.length || (p.specs.suspension !== null && f.suspension.includes(p.specs.suspension)),
  brakes: (p, f) => !f.brakes.length || p.specs.brakes.some((b) => f.brakes.includes(b)),
  foldable: (p, f) => !f.foldable || p.specs.foldable === true,
  removable: (p, f) => !f.removable || p.specs.removable === true,
  dualMotor: (p, f) => !f.dualMotor || p.specs.motorLayout === "dual_hub",
  inStock: (p, f) => !f.inStock || p.stock > 0,
  onSale: (p, f) => !f.onSale || p.compareAt !== null,
};

const passes = (product: Product, filters: Filters, except?: FilterKey) =>
  (Object.keys(tests) as FilterKey[]).every((key) => key === except || tests[key](product, filters));

/** Sorts by a value; products without the value go last whatever the direction. */
const by = (value: (p: Product) => number | null, direction: 1 | -1) => (a: Product, b: Product) => {
  const x = value(a);
  const y = value(b);
  if (x === null || y === null) return Number(x === null) - Number(y === null);
  return (x - y) * direction;
};

const comparators: Record<Exclude<Sort, "recommended">, (a: Product, b: Product) => number> = {
  price_asc: by((p) => p.price, 1),
  price_desc: by((p) => p.price, -1),
  range: by((p) => p.specs.range, -1),
  power: by((p) => strongestPower(p.specs), -1),
  weight: by((p) => p.specs.weight, 1),
  rating: by((p) => p.rating, -1),
  newest: (a, b) => b.createdAt.localeCompare(a.createdAt),
};
const recommended = (a: Product, b: Product) =>
  Number(b.stock > 0) - Number(a.stock > 0) ||
  Number(isVehicle(b.kind)) - Number(isVehicle(a.kind)) ||
  Number(b.isFeatured) - Number(a.isFeatured) ||
  a.price - b.price;

export function applyFilters(products: Product[], filters: Filters): Product[] {
  const found = searchProducts(products, filters.q).filter((p) => passes(p, filters));
  if (filters.sort !== "recommended") return found.sort(comparators[filters.sort]);
  // A search is already ordered by how well it matches.
  return filters.q ? found : found.sort(recommended);
}

export type Facets = {
  brands: { slug: string; name: string; count: number }[];
  suspension: { value: Suspension; count: number }[];
  brakes: { value: Brake; count: number }[];
  flags: Record<"foldable" | "removable" | "dualMotor" | "inStock" | "onSale", number>;
  price: { min: number; max: number } | null;
  hasVehicles: boolean;
};

/** Counts for each option, with the other filters applied, so no option promises results it does not have. */
export function facetsFor(products: Product[], filters: Filters): Facets {
  const base = searchProducts(products, filters.q);
  const pool = (except: FilterKey) => base.filter((p) => passes(p, filters, except));

  const brands = new Map<string, { slug: string; name: string; count: number }>();
  for (const p of base) if (p.brand && !brands.has(p.brand.slug)) brands.set(p.brand.slug, { slug: p.brand.slug, name: p.brand.name, count: 0 });
  for (const p of pool("brands")) if (p.brand) brands.get(p.brand.slug)!.count++;

  const count = (except: FilterKey, test: (p: Product) => boolean) => pool(except).filter(test).length;
  const prices = base.map((p) => p.price);
  return {
    brands: [...brands.values()].sort((a, b) => a.name.localeCompare(b.name)),
    suspension: suspensions
      .filter((value) => base.some((p) => p.specs.suspension === value))
      .map((value) => ({ value, count: count("suspension", (p) => p.specs.suspension === value) })),
    brakes: brakeKinds
      .filter((value) => base.some((p) => p.specs.brakes.includes(value)))
      .map((value) => ({ value, count: count("brakes", (p) => p.specs.brakes.includes(value)) })),
    flags: {
      foldable: count("foldable", (p) => p.specs.foldable === true),
      removable: count("removable", (p) => p.specs.removable === true),
      dualMotor: count("dualMotor", (p) => p.specs.motorLayout === "dual_hub"),
      inStock: count("inStock", (p) => p.stock > 0),
      onSale: count("onSale", (p) => p.compareAt !== null),
    },
    price: prices.length ? { min: Math.min(...prices), max: Math.max(...prices) } : null,
    hasVehicles: base.some((p) => isVehicle(p.kind)),
  };
}
