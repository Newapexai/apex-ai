import { createServerClient } from "@supabase/ssr";
import { type NextRequest, NextResponse } from "next/server";
import { defaultLocale, isLocale, type Locale } from "@/i18n/config";
import { sessionCookie } from "@/lib/supabase/cookies";
import { isConfigured, SUPABASE_KEY, SUPABASE_URL } from "@/lib/supabase/env";

/** The visitor's earlier choice, then the browser's languages, then Romanian. */
function preferredLocale(request: NextRequest): Locale {
  const chosen = request.cookies.get("locale")?.value;
  if (isLocale(chosen)) return chosen;
  const accepted = (request.headers.get("accept-language") ?? "")
    .split(",")
    .map((part) => part.trim().slice(0, 2).toLowerCase())
    .find((language) => isLocale(language));
  return (accepted as Locale | undefined) ?? defaultLocale;
}

export async function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const [, first, second] = pathname.split("/");
  if (first !== "admin" && !isLocale(first)) {
    const url = request.nextUrl.clone();
    url.pathname = `/${preferredLocale(request)}${pathname === "/" ? "" : pathname}`;
    return NextResponse.redirect(url);
  }

  // Pages with personal content need a fresh session. Everything else is the same for all visitors.
  const isPersonal = first === "admin" || ["account", "checkout", "order"].includes(second);
  const hasSession = request.cookies.getAll().some((cookie) => cookie.name.startsWith("sb-"));
  let response = NextResponse.next({ request });
  if (!isPersonal || !hasSession || !isConfigured) return response;

  const supabase = createServerClient(SUPABASE_URL, SUPABASE_KEY, {
    cookieOptions: sessionCookie,
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll(list) {
        for (const { name, value } of list) request.cookies.set(name, value);
        response = NextResponse.next({ request });
        for (const { name, value, options } of list) response.cookies.set(name, value, options);
      },
    },
  });
  await supabase.auth.getClaims();
  return response;
}

export const config = { matcher: "/((?!api/|auth/|_next/|.*\\.).*)" };
