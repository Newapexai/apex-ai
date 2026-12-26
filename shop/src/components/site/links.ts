import type { Kind } from "@/lib/catalog/types";

/** Menu order. The slugs are the category slugs created by the base-content migration. */
export const menu: { key: "scooters" | "ebikes" | "dirtbikes" | "accessories" | "parts"; kind: Kind; href: string }[] = [
  { key: "scooters", kind: "scooter", href: "/shop/electric-scooters" },
  { key: "ebikes", kind: "ebike", href: "/shop/electric-bikes" },
  { key: "dirtbikes", kind: "dirtbike", href: "/shop/electric-dirt-bikes" },
  { key: "accessories", kind: "accessory", href: "/shop/accessories" },
  { key: "parts", kind: "part", href: "/shop/spare-parts" },
];
