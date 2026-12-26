import { type Catalog, isVehicle, type Product, strongestPower } from "./types";

/** Accessories and parts for a vehicle: exact matches first, then those for the whole kind; in stock before sold out. */
export function accessoriesFor(catalog: Catalog, vehicle: Product): Product[] {
  const score = new Map<string, number>();
  for (const fit of catalog.fits) {
    const value = fit.vehicleId === vehicle.id ? 2 : fit.kind === vehicle.kind ? 1 : 0;
    if (value) score.set(fit.accessoryId, Math.max(score.get(fit.accessoryId) ?? 0, value));
  }
  return catalog.products
    .filter((p) => score.has(p.id))
    .sort((a, b) => Number(b.stock > 0) - Number(a.stock > 0) || score.get(b.id)! - score.get(a.id)! || a.price - b.price);
}

/** The vehicles and kinds that an accessory or part fits. */
export function fitsWhat(catalog: Catalog, accessory: Product) {
  const fits = catalog.fits.filter((f) => f.accessoryId === accessory.id);
  return {
    vehicles: catalog.products.filter((p) => fits.some((f) => f.vehicleId === p.id)),
    kinds: fits.flatMap((f) => (f.kind ? [f.kind] : [])),
  };
}

/** Vehicles of the same kind, closest in price and power. */
export function similarTo(catalog: Catalog, product: Product, limit = 4): Product[] {
  const distance = (other: Product) => {
    const ratio = (a: number, b: number) => Math.abs(Math.log(a / b));
    const a = strongestPower(product.specs);
    const b = strongestPower(other.specs);
    return ratio(other.price, product.price) + (a && b ? ratio(b, a) * 0.5 : 0.5) + (other.stock > 0 ? 0 : 1);
  };
  return catalog.products
    .filter((p) => p.id !== product.id && p.kind === product.kind)
    .sort((a, b) => distance(a) - distance(b))
    .slice(0, limit);
}

/** Suggestions for the cart: what fits the vehicles in it, without what is already there. */
export function goesWith(catalog: Catalog, productIds: string[], limit = 4): Product[] {
  const inCart = new Set(productIds);
  const lists = catalog.products.filter((p) => inCart.has(p.id) && isVehicle(p.kind)).map((v) => accessoriesFor(catalog, v));
  return [...new Set(lists.flat())].filter((p) => !inCart.has(p.id) && p.stock > 0).slice(0, limit);
}
