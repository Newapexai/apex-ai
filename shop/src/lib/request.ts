import "server-only";
import { createHash } from "node:crypto";
import { headers } from "next/headers";
import { serviceClient } from "./supabase/service";

/**
 * The visitor's address. Which header can be trusted depends on the hosting: only one that the platform itself writes
 * may be used, because a visitor can send any other. CLIENT_IP_HEADER names it (see .env.example).
 */
export async function clientIp(): Promise<string> {
  const value = (await headers()).get(process.env.CLIENT_IP_HEADER || "x-forwarded-for");
  return value?.split(",")[0].trim() || "unknown";
}

/** True while the visitor is under the limit. Addresses are stored only as a hash. */
export async function withinLimit(action: string, max: number, seconds: number, subject?: string): Promise<boolean> {
  const who = createHash("sha256").update(`${process.env.SUPABASE_SECRET_KEY}:${subject ?? (await clientIp())}`).digest("hex").slice(0, 32);
  const { data, error } = await serviceClient().rpc("hit_rate_limit", { p_key: `${action}:${who}`, p_max: max, p_seconds: seconds });
  if (error) throw new Error(`Rate limit check failed: ${error.message}`);
  return data;
}
