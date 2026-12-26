import "server-only";
import type { PostgrestError } from "@supabase/supabase-js";
import { forbidden, redirect } from "next/navigation";
import { getDictionary } from "@/i18n";
import { type I18nText, pick } from "@/i18n/config";
import { getRole, getUser } from "./session";
import { sessionClient } from "./supabase/server";

/** The database checks the role again on every query; this only decides what page to show. */
export async function requireStaff() {
  const user = await getUser();
  if (!user) redirect("/ro/login?next=/admin");
  const role = await getRole();
  if (role !== "staff" && role !== "admin") forbidden();
  return { user, isAdmin: role === "admin", db: await sessionClient() };
}

export type Result = { ok?: true; error?: string; at?: number };
export const saved = (): Result => ({ ok: true, at: Date.now() });
export const failed = (error: string): Result => ({ error, at: Date.now() });

const known: Record<string, string> = {
  negative_stock: "Stock cannot go below zero.",
  order_closed: "This order is already cancelled or returned.",
  not_delivered: "Only a delivered order can be returned.",
  last_admin: "The shop needs at least one admin.",
  no_variants: "Add at least one version with an SKU.",
  product_not_found: "This product no longer exists.",
};
const codes: Record<string, string> = {
  "23505": "This web address, SKU or code is already used.",
  "23503": "It is still in use elsewhere, so it cannot be deleted.",
  "23514": "One of the values is not allowed. Check prices, dates and links.",
  "42501": "Your account is not allowed to do this.",
};
/** Turns a database error into something a shop owner can act on. */
export function explain(error: PostgrestError | { message: string; code?: string }): Result {
  const text = known[error.message] ?? codes[error.code ?? ""];
  if (!text) console.error("admin:", error.code, error.message);
  return failed(text ?? "Not saved because of an error. Try again.");
}

export const en = getDictionary("en");
export const name = (text: unknown) => pick(text as I18nText | null, "en");
