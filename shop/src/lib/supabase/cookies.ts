import { SITE_URL } from "./env";

/** The browser never needs to read the session itself, so scripts on the page cannot either. */
export const sessionCookie = { httpOnly: true, secure: SITE_URL.startsWith("https://"), sameSite: "lax", path: "/" } as const;

/** Readable marker without any secret: tells the page that asking for account data is worth a request. */
export const SIGNED_IN = "signed-in";
