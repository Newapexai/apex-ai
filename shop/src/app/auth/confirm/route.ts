import type { EmailOtpType } from "@supabase/supabase-js";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import type { NextRequest } from "next/server";
import { defaultLocale, isLocale } from "@/i18n/config";
import { innerPath } from "@/lib/safe-path";
import { SIGNED_IN } from "@/lib/supabase/cookies";
import { SITE_URL } from "@/lib/supabase/env";
import { sessionClient } from "@/lib/supabase/server";

/** Links from the confirmation and password e-mails. Works with the templates in supabase/templates and with Supabase's own. */
export async function GET(request: NextRequest) {
  const query = request.nextUrl.searchParams;
  const requested = query.get("l") ?? "";
  const locale = isLocale(requested) ? requested : defaultLocale;
  const next = innerPath(query.get("next"));
  const code = query.get("code");
  const tokenHash = query.get("token_hash");
  const auth = (await sessionClient()).auth;

  const { error } = tokenHash
    ? await auth.verifyOtp({ token_hash: tokenHash, type: (query.get("type") ?? "email") as EmailOtpType })
    : code
      ? await auth.exchangeCodeForSession(code)
      : { error: new Error("no token") };
  if (!error) {
    (await cookies()).set(SIGNED_IN, "1", { path: "/", maxAge: 31_536_000, sameSite: "lax", secure: SITE_URL.startsWith("https://") });
    redirect(`/${locale}${next}`);
  }
  // Supabase's own link confirms the address first and only then comes here. Opened in another browser, there is
  // no session to finish, but the account works.
  redirect(`/${locale}/login?${code && next !== "/reset-password" ? "confirmed" : "invalid"}=1`);
}
