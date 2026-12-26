import type { Metadata, Viewport } from "next";
import { Suspense } from "react";
import "../globals.css";
import { LogoutButton } from "@/components/account/logout-button";
import { AdminNav } from "@/components/admin/nav";
import { fontClasses } from "@/lib/fonts";
import { getRole, getUser } from "@/lib/session";
import { sessionClient } from "@/lib/supabase/server";

export const metadata: Metadata = { title: { default: "Admin", template: "%s | Admin" }, robots: { index: false, follow: false } };
export const viewport: Viewport = { themeColor: "#0a0a0b", colorScheme: "dark" };
/** Everything here depends on who is signed in, so nothing is prepared in advance. */
export const instant = false;

export default function AdminLayout({ children }: LayoutProps<"/admin">) {
  return (
    <html lang="en" className={fontClasses} suppressHydrationWarning>
      <body className="min-h-dvh lg:grid lg:grid-cols-[16rem_minmax(0,1fr)]">
        <a href="#main" className="btn btn-primary fixed top-2 left-2 z-50 -translate-y-20 focus:translate-y-0">Skip to content</a>
        <div className="sticky top-0 z-20 flex flex-col border-line bg-coal max-lg:border-b lg:h-dvh lg:overflow-y-auto lg:border-r">
          <div className="flex items-center justify-between gap-4 px-5 pt-4 lg:pt-6 lg:pb-2">
            <p className="font-display text-3xl font-extrabold">Admin</p>
            {/* The shop has another root layout, so this is a full page load. */}
            {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
            <a href="/ro" className="link text-sm text-mist">View shop</a>
          </div>
          <Suspense><Sidebar /></Suspense>
        </div>
        <main id="main" tabIndex={-1} className="min-w-0 px-4 py-8 outline-none sm:px-8 lg:py-10">
          <Suspense fallback={<p role="status" className="text-mist">Loading…</p>}>{children}</Suspense>
        </main>
      </body>
    </html>
  );
}

async function Sidebar() {
  // The page itself refuses visitors without a role; here there is only nothing to show.
  const [user, role] = await Promise.all([getUser(), getRole()]);
  if (!user || (role !== "staff" && role !== "admin")) return null;
  const db = await sessionClient();
  const count = { count: "exact", head: true } as const;
  const [orders, reviews, messages] = await Promise.all([
    db.from("orders").select("id", count).eq("status", "pending"),
    db.from("reviews").select("id", count).eq("status", "pending"),
    db.from("contact_messages").select("id", count).eq("is_handled", false),
  ]);
  return (
    <>
      <AdminNav waiting={{ orders: orders.count ?? 0, reviews: reviews.count ?? 0, messages: messages.count ?? 0 }} />
      <div className="mt-auto space-y-1 border-t border-line p-4 max-lg:hidden">
        <p className="truncate px-2 text-sm text-fog" title={user.email}>{user.email}</p>
        <LogoutButton label="Sign out" to="/ro" className="btn btn-quiet w-full justify-start px-2" />
      </div>
    </>
  );
}
