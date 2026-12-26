import type { Catalog, Kind, Product, Specs } from "@/lib/catalog/types";
import { defaults } from "@/lib/settings-schema";
import type { Zone } from "@/lib/shipping";

const unknown: Specs = {
  motorLayout: null, motorPower: null, peakPower: null, batteryV: null, batteryAh: null, batteryWh: null, range: null, speed: null, charge: null, suspension: null,
  brakes: [], tire: null, weight: null, maxLoad: null, water: null, foldable: null, removable: null,
};
const slugs: Record<Kind, string> = { scooter: "electric-scooters", ebike: "electric-bikes", dirtbike: "electric-dirt-bikes", accessory: "accessories", part: "spare-parts" };
const categoryNames: Record<Kind, { ro: string; ru: string; en: string }> = {
  scooter: { ro: "Trotinete electrice", ru: "Электросамокаты", en: "Electric scooters" }, ebike: { ro: "Biciclete electrice", ru: "Электровелосипеды", en: "Electric bikes" },
  dirtbike: { ro: "Motociclete electrice off-road", ru: "Внедорожные электромотоциклы", en: "Electric dirt bikes" }, accessory: { ro: "Accesorii", ru: "Аксессуары", en: "Accessories" },
  part: { ro: "Piese de schimb", ru: "Запчасти", en: "Spare parts" },
};
const brand = (slug: string, name: string) => ({ id: slug, slug, name });
const brands = {
  kukirin: brand("kukirin", "KuKirin"), joyor: brand("joyor", "Joyor"), ootd: brand("ootd", "OOTD"), engwe: brand("engwe", "ENGWE"), talaria: brand("talaria", "Talaria"), surron: brand("surron", "Sur-Ron"),
};

export function product(slug: string, kind: Kind, name: string | Product["name"], price: number, extra: Partial<Omit<Product, "specs" | "brand">> & { specs?: Partial<Specs>; brand?: keyof typeof brands } = {}): Product {
  const { specs, brand: brandKey, ...rest } = extra;
  const stock = extra.stock ?? 5;
  return {
    id: slug, slug, kind, name: typeof name === "string" ? { ro: name } : name, summary: { ro: `Descriere ${slug}` }, description: null, category: { slug: slugs[kind], name: categoryNames[kind] },
    brand: brandKey ? brands[brandKey] : null, price, hasPriceRange: false, compareAt: null, specs: { ...unknown, ...specs }, extraSpecs: [], warrantyMonths: null, shippingWeight: specs?.weight ?? 1,
    variants: [{ id: `${slug}-v`, sku: slug, title: null, imageUrl: null, price, stock, low: 2 }], media: [], stock, isFeatured: false, isStaffPick: false, isDemo: true, rating: null, ratingCount: 0,
    createdAt: "2026-01-01T00:00:00Z", updatedAt: "2026-01-01T00:00:00Z", ...rest,
  };
}

const products: Product[] = [
  product("kukirin-s1-max", "scooter", "KuKirin S1 Max", 7490, { brand: "kukirin", isStaffPick: true, specs: { motorPower: 350, peakPower: 500, range: 39, speed: 25, weight: 16, maxLoad: 100, foldable: true, suspension: "dual", brakes: ["electronic"], motorLayout: "hub", water: "IP54" } }),
  product("kukirin-g2-max", "scooter", "KuKirin G2 Max", 13900, { brand: "kukirin", isFeatured: true, compareAt: 15900, specs: { motorPower: 1000, range: 80, speed: 55, weight: 31, maxLoad: 120, foldable: true, suspension: "dual", brakes: ["mechanical_disc"], motorLayout: "hub" } }),
  product("kukirin-g4", "scooter", "KuKirin G4", 21900, { brand: "kukirin", specs: { motorPower: 2000, range: 75, speed: 70, weight: 38, maxLoad: 120, foldable: true, suspension: "dual", brakes: ["hydraulic_disc"], motorLayout: "hub" } }),
  product("joyor-s5-z", "scooter", "Joyor S5-Z", 12900, { brand: "joyor", specs: { motorPower: 600, range: 55, speed: 25, weight: 24, maxLoad: 120, foldable: true, suspension: "dual", brakes: ["mechanical_disc"], motorLayout: "hub" } }),
  product("joyor-s10-s-z", "scooter", "Joyor S10-S-Z", 23900, { brand: "joyor", stock: 0, specs: { motorPower: 2000, range: 85, speed: 25, weight: 36, maxLoad: 120, foldable: true, suspension: "dual", brakes: ["hydraulic_disc"], motorLayout: "dual_hub" } }),
  product("ootd-t30", "scooter", "OOTD T30", 49900, { brand: "ootd", specs: { peakPower: 8000, range: 100, speed: 85, weight: 52, maxLoad: 200, foldable: true, suspension: "dual", brakes: ["hydraulic_disc"], motorLayout: "dual_hub" } }),
  product("engwe-ep-2-pro", "ebike", "ENGWE EP-2 Pro", 19900, { brand: "engwe", isStaffPick: true, specs: { motorPower: 250, range: 120, speed: 25, weight: 31.5, maxLoad: 120, foldable: true, removable: true, suspension: "front", brakes: ["mechanical_disc"], motorLayout: "hub" } }),
  product("engwe-l20-boost", "ebike", "ENGWE L20 Boost", 21900, { brand: "engwe", specs: { motorPower: 250, range: 90, speed: 25, weight: 33, foldable: true, removable: true, brakes: ["mechanical_disc"], motorLayout: "hub" } }),
  product("talaria-sting-r-mx4", "dirtbike", "Talaria Sting R MX4", 79900, { brand: "talaria", specs: { peakPower: 8000, range: 80, speed: 85, weight: 66, suspension: "dual", brakes: ["hydraulic_disc"], motorLayout: "mid" } }),
  product("surron-light-bee-x", "dirtbike", "Sur-Ron Light Bee X", 84900, { brand: "surron", isFeatured: true, specs: { peakPower: 6000, range: 75, speed: 75, weight: 57, suspension: "dual", brakes: ["hydraulic_disc"], motorLayout: "mid" } }),
  product("surron-ultra-bee-hp", "dirtbike", "Sur-Ron Ultra Bee HP", 129900, { brand: "surron", stock: 1, specs: { peakPower: 21000, range: 140, speed: 95, weight: 88, suspension: "dual", brakes: ["hydraulic_disc"], motorLayout: "mid" } }),
  product("ootd-helmet", "accessory", { ro: "Cască OOTD", ru: "Шлем OOTD", en: "OOTD helmet" }, 890, { brand: "ootd" }),
  product("engwe-phone-mount", "accessory", { ro: "Suport de telefon ENGWE", ru: "Держатель для телефона ENGWE", en: "ENGWE phone mount" }, 390, { brand: "engwe" }),
  product("kukirin-g2-max-tyre", "part", { ro: "Anvelopă pentru KuKirin G2 Max", ru: "Покрышка для KuKirin G2 Max", en: "KuKirin G2 Max tyre" }, 650, { brand: "kukirin" }),
  product("kukirin-g4-charger", "part", { ro: "Încărcător KuKirin G4", ru: "Зарядное устройство KuKirin G4", en: "KuKirin G4 charger" }, 1290, { brand: "kukirin" }),
];

export const catalog: Catalog = {
  products,
  categories: (Object.keys(slugs) as Kind[]).map((kind) => ({ id: kind, slug: slugs[kind], kind, name: categoryNames[kind], description: null, imageUrl: null })),
  brands: Object.values(brands),
  fits: [
    { accessoryId: "ootd-helmet", vehicleId: null, kind: "scooter" }, { accessoryId: "ootd-helmet", vehicleId: null, kind: "ebike" }, { accessoryId: "engwe-phone-mount", vehicleId: null, kind: "ebike" },
    { accessoryId: "kukirin-g2-max-tyre", vehicleId: "kukirin-g2-max", kind: null }, { accessoryId: "kukirin-g4-charger", vehicleId: "kukirin-g4", kind: null },
  ],
};

const zone = (id: string, regions: string[], basePrice: number, freeOver: number | null): Zone => ({
  id, name: { ro: id }, regions, basePrice, includedKg: 5, pricePerExtraKg: 5, freeOver, etaMin: 1, etaMax: 3, codAllowed: true,
});
export const zones = [zone("Chișinău", ["chisinau"], 80, 5000), zone("Nord", ["balti", "soroca", "edinet"], 150, null), zone("Sud", ["cahul", "ungheni"], 160, null)];
export const settings = { store: defaults.store, commerce: { ...defaults.commerce, eur_rate: 20, cod_enabled: true, pickup_enabled: true } };
