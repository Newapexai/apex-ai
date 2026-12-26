"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { z } from "zod";
import { isLocale, type Locale } from "@/i18n/config";
import { withinLimit } from "@/lib/request";
import { innerPath } from "@/lib/safe-path";
import { SIGNED_IN } from "@/lib/supabase/cookies";
import { SITE_URL } from "@/lib/supabase/env";
import { sessionClient } from "@/lib/supabase/server";

export type AuthError = "invalid_credentials" | "email_not_confirmed" | "weak_password" | "same_password" | "invalid" | "rate_limited" | "not_signed_in" | "server";
export type AuthState = { error?: AuthError; sentTo?: string };

const email = z.string().trim().toLowerCase().max(254).pipe(z.email());
const password = z.string().min(8).max(72);
const YEAR = 31_536_000;

function errorFrom(error: { code?: string; status?: number; message: string }): AuthError {
  switch (error.code) {
    case "invalid_credentials": return "invalid_credentials";
    case "email_not_confirmed": return "email_not_confirmed";
    case "weak_password": return "weak_password";
    case "same_password": return "same_password";
    case "email_address_invalid": case "validation_failed": return "invalid";
    case "over_email_send_rate_limit": case "over_request_rate_limit": return "rate_limited";
  }
  console.error("auth:", error.code ?? error.status, error.message);
  return "server";
}
const confirmUrl = (locale: Locale, next: string) => `${SITE_URL}/auth/confirm?l=${locale}&next=${encodeURIComponent(next)}`;

async function markSignedIn() {
  (await cookies()).set(SIGNED_IN, "1", { path: "/", maxAge: YEAR, sameSite: "lax", secure: SITE_URL.startsWith("https://") });
}

export async function signIn(locale: Locale, next: string, _: AuthState, form: FormData): Promise<AuthState> {
  const input = z.object({ email, password: z.string().min(1).max(200) }).safeParse(Object.fromEntries(form));
  if (!input.success) return { error: "invalid" };
  // Per visitor and per account, so neither one address nor many addresses can guess a password.
  if (!(await withinLimit("login", 20, 600)) || !(await withinLimit("login", 10, 600, input.data.email))) return { error: "rate_limited" };
  const { error } = await (await sessionClient()).auth.signInWithPassword(input.data);
  if (error) return { error: errorFrom(error) };
  await markSignedIn();
  const target = innerPath(next);
  redirect(target.startsWith("/admin") ? target : `/${isLocale(locale) ? locale : "ro"}${target}`);
}

export async function signUp(locale: Locale, next: string, _: AuthState, form: FormData): Promise<AuthState> {
  const input = z.object({ email, name: z.string().trim().min(2).max(120), password: z.string().max(200) }).safeParse(Object.fromEntries(form));
  if (!input.success || !isLocale(locale)) return { error: "invalid" };
  if (!password.safeParse(input.data.password).success) return { error: "weak_password" };
  if (!(await withinLimit("signup", 6, 3600))) return { error: "rate_limited" };
  const { data, error } = await (await sessionClient()).auth.signUp({
    email: input.data.email, password: input.data.password,
    options: { data: { full_name: input.data.name, locale }, emailRedirectTo: confirmUrl(locale, innerPath(next)) },
  });
  if (error) return { error: errorFrom(error) };
  if (data.session) {
    // Only when e-mail confirmation is switched off in Supabase.
    await markSignedIn();
    redirect(`/${locale}${innerPath(next)}`);
  }
  // Supabase answers the same way when the address already has an account, so nobody can probe for customers.
  return { sentTo: input.data.email };
}

export async function forgotPassword(locale: Locale, _: AuthState, form: FormData): Promise<AuthState> {
  const input = email.safeParse(form.get("email"));
  if (!input.success || !isLocale(locale)) return { error: "invalid" };
  if (!(await withinLimit("forgot", 5, 3600))) return { error: "rate_limited" };
  const { error } = await (await sessionClient()).auth.resetPasswordForEmail(input.data, { redirectTo: confirmUrl(locale, "/reset-password") });
  if (error && errorFrom(error) !== "rate_limited") return { error: errorFrom(error) };
  return { sentTo: input.data };
}

export async function resetPassword(locale: Locale, _: AuthState, form: FormData): Promise<AuthState> {
  const input = password.safeParse(form.get("password"));
  if (!input.success) return { error: "weak_password" };
  const db = await sessionClient();
  const { data } = await db.auth.getClaims();
  if (!data) return { error: "not_signed_in" };
  const { error } = await db.auth.updateUser({ password: input.data });
  if (error) return { error: errorFrom(error) };
  // Whoever knew the old password is signed out everywhere else.
  await db.auth.signOut({ scope: "others" });
  redirect(`/${isLocale(locale) ? locale : "ro"}/account?password=1`);
}

/** The caller then loads a fresh document, so nothing of the account stays in memory. */
export async function signOut(): Promise<void> {
  await (await sessionClient()).auth.signOut();
  (await cookies()).delete(SIGNED_IN);
}
