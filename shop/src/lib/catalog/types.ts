import type { I18nText } from "@/i18n/config";
import type { Enums } from "@/lib/supabase/database.types";

export type Kind = Enums<"product_kind">;
export type Brake = Enums<"brake_kind">;
export type Suspension = Enums<"suspension_kind">;
export type MotorLayout = Enums<"motor_layout">;

export const vehicleKinds = ["scooter", "ebike", "dirtbike"] as const satisfies readonly Kind[];
export const isVehicle = (kind: Kind): boolean => (vehicleKinds as readonly Kind[]).includes(kind);

export type Category = { id: string; slug: string; kind: Kind; name: I18nText; description: I18nText | null; imageUrl: string | null };
export type Brand = { id: string; slug: string; name: string };
export type Variant = { id: string; sku: string; title: I18nText | null; imageUrl: string | null; price: number; stock: number; low: number };
export type Media = { type: "image" | "video"; url: string; poster: string | null; alt: I18nText | null; fit: "contain" | "cover" };

/** null always means that the maker has not published the value. */
export type Specs = {
  motorLayout: MotorLayout | null;
  motorPower: number | null;
  peakPower: number | null;
  batteryV: number | null;
  batteryAh: number | null;
  batteryWh: number | null;
  range: number | null;
  speed: number | null;
  charge: number | null;
  suspension: Suspension | null;
  brakes: Brake[];
  tire: number | null;
  weight: number | null;
  maxLoad: number | null;
  water: string | null;
  foldable: boolean | null;
  removable: boolean | null;
};

export type Product = {
  id: string;
  slug: string;
  name: I18nText;
  summary: I18nText | null;
  description: I18nText | null;
  kind: Kind;
  category: { slug: string; name: I18nText };
  brand: Brand | null;
  /** Lowest price among the versions. */
  price: number;
  hasPriceRange: boolean;
  compareAt: number | null;
  specs: Specs;
  extraSpecs: { label: I18nText; value: I18nText }[];
  warrantyMonths: number | null;
  shippingWeight: number;
  variants: Variant[];
  media: Media[];
  stock: number;
  isFeatured: boolean;
  isStaffPick: boolean;
  isDemo: boolean;
  rating: number | null;
  ratingCount: number;
  createdAt: string;
  updatedAt: string;
};

export type Catalog = {
  products: Product[];
  categories: Category[];
  brands: Brand[];
  /** Which accessory fits which vehicle, by exact model or by kind. */
  fits: { accessoryId: string; vehicleId: string | null; kind: Kind | null }[];
};

export const REAL_RANGE = 0.6;
/** Makers measure range in ideal conditions; the site plans with 60% of the claim. */
export const realRange = (claimed: number) => Math.round(claimed * REAL_RANGE);

/** Kilowatts beat watts for the big machines, but the peak figure is what makers print. */
export const power = (specs: Specs) => specs.motorPower ?? specs.peakPower;
export const strongestPower = (specs: Specs) => Math.max(specs.motorPower ?? 0, specs.peakPower ?? 0) || null;
