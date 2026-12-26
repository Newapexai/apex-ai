import "server-only";
import { connection } from "next/server";
import { cache } from "react";
import { isConfigured } from "./supabase/env";
import { sessionClient } from "./supabase/server";

/** The signed-in customer, checked against the token's signature; null for guests. */
export const getUser = cache(async (): Promise<{ id: string; email: string } | null> => {
  if (!isConfigured) return null;
  // Who is signed in is known only at request time; checking a token also reads the clock.
  await connection();
  const db = await sessionClient();
  const { data } = await db.auth.getClaims();
  return data ? { id: data.claims.sub, email: String(data.claims.email ?? "") } : null;
});

/** Role from the database, not from the token, so a removed role stops working at once. */
export const getRole = cache(async (): Promise<"customer" | "staff" | "admin" | null> => {
  const user = await getUser();
  if (!user) return null;
  const { data } = await (await sessionClient()).from("profiles").select("role").eq("id", user.id).maybeSingle();
  return data?.role ?? null;
});
