import type { Dictionary } from "./index";

/** Only the sections that client components read are sent to the browser. */
export const clientSections = ["nav", "demo", "home", "shop", "product", "specs", "reviews", "cart", "checkout", "order", "wishlist", "compare", "auth", "account", "contact", "track", "shippingCalc", "assistant", "common"] as const;
export type ClientDictionary = Pick<Dictionary, (typeof clientSections)[number]>;
