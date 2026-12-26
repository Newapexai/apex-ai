/** Accepts only a path on this site, so a crafted link cannot send a customer elsewhere after signing in. */
export function innerPath(value: unknown, fallback = "/account"): string {
  if (typeof value !== "string" || value.length > 300 || !/^\/(?![/\\])[^\\\s]*$/.test(value)) return fallback;
  return new URL(value, "http://x").origin === "http://x" ? value : fallback;
}
