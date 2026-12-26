import { LayoutDashboard } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { Addresses, ProfileForm, ReviewForm } from "@/components/account/account-forms";
import { LogoutButton } from "@/components/account/logout-button";
import { LinePhoto } from "@/components/cart/line-photo";
import { Stars } from "@/components/ui/stars";
import { getDictionary } from "@/i18n";
import { fill, type I18nText, type Locale, pick } from "@/i18n/config";
import { formatDate, formatMdl } from "@/lib/format";
import { regionOptions } from "@/lib/regions";
import { pageMeta } from "@/lib/seo";
import { getUser } from "@/lib/session";
import { sessionClient } from "@/lib/supabase/server";

type Props = PageProps<"/[locale]/account">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  return pageMeta(locale, "/account", { title: getDictionary(locale).account.title, index: false });
}

export default async function AccountPage({ params, searchParams }: Props) {
  const locale = (await params).locale as Locale;
  return <div className="shell pt-8 lg:pt-12"><Suspense fallback={<div aria-hidden className="h-[40rem]" />}><Account locale={locale} searchParams={searchParams} /></Suspense></div>;
}

async function Account({ locale, searchParams }: { locale: Locale; searchParams: Props["searchParams"] }) {
  const user = await getUser();
  if (!user) redirect(`/${locale}/login`);
  const t = getDictionary(locale);
  const a = t.account;
  const db = await sessionClient();
  const [{ data: profile }, { data: addresses }, { data: orders }, { data: reviews }, query] = await Promise.all([
    db.from("profiles").select("full_name, phone, locale, email, role").eq("id", user.id).maybeSingle(),
    db.from("addresses").select("id, full_name, phone, region, city, street, postal_code, is_default").eq("user_id", user.id).order("created_at"),
    // Staff may read every order, so the customer's own are asked for by id.
    db.from("orders").select("id, number, access_token, status, total, created_at, is_demo, order_items (product_id, name, image_url, quantity)").eq("user_id", user.id).order("created_at", { ascending: false }).limit(50),
    db.from("reviews").select("product_id, rating, title, status, products (name)").eq("user_id", user.id).order("created_at", { ascending: false }),
    searchParams,
  ]);
  const reviewed = new Set(reviews?.map((r) => r.product_id));
  const toReview = new Map((orders ?? []).filter((o) => o.status === "delivered" && !o.is_demo).flatMap((o) => o.order_items).filter((i) => i.product_id && !reviewed.has(i.product_id)).map((i) => [i.product_id!, i]));
  const heading = "mb-6 text-[2.25rem]";
  return (
    <>
      <header className="flex flex-wrap items-end justify-between gap-6 pb-10">
        <div>
          <h1 className="text-[clamp(2.75rem,6vw,4.75rem)] font-extrabold">{a.title}</h1>
          <p className="mt-3 text-lg text-mist">{profile?.full_name ? fill(a.hello, { name: profile.full_name }) : user.email}</p>
          {query.password === "1" && <p role="status" className="mt-3 text-ok">{t.auth.passwordSaved}</p>}
        </div>
        <div className="flex flex-wrap gap-3">
          {/* The admin has its own root layout, so this is a full page load. */}
          {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
          {profile && profile.role !== "customer" && <a href="/admin" className="btn btn-primary"><LayoutDashboard className="size-4" aria-hidden />{a.admin}</a>}
          <LogoutButton label={a.logout} to={`/${locale}`} />
        </div>
      </header>
      <div className="space-y-16">
        {toReview.size > 0 && (
          <section aria-labelledby="to-review" className="border-t border-line pt-8">
            <h2 id="to-review" className={heading}>{a.toReview}</h2>
            <ul className="space-y-4">
              {[...toReview].map(([id, item]) => (
                <li key={id} className="flex flex-wrap items-center gap-4 border-b border-line pb-4"><LinePhoto src={item.image_url} className="size-16" /><p className="mr-auto font-medium">{pick(item.name as I18nText, locale)}</p><ReviewForm productId={id} name={pick(item.name as I18nText, locale)} /></li>
              ))}
            </ul>
          </section>
        )}
        <section aria-labelledby="orders" className="border-t border-line pt-8">
          <h2 id="orders" className={heading}>{a.orders}</h2>
          {orders?.length ? (
            <ul className="divide-y divide-line border-y border-line">
              {orders.map((order) => (
                <li key={order.id}>
                  <Link href={`/${locale}/order/${order.access_token}`} className="group flex flex-wrap items-center gap-x-6 gap-y-2 py-4">
                    <span className="flex -space-x-4">{order.order_items.slice(0, 3).map((i, n) => <LinePhoto key={n} src={i.image_url} className="size-14 ring-2 ring-ink" />)}</span>
                    <span className="mr-auto"><span className="block font-medium underline-offset-4 group-hover:underline">{fill(t.order.title, { number: order.number })}</span><span className="block text-sm text-fog">{formatDate(order.created_at, locale)}{order.is_demo && `, ${t.demo.badge}`}</span></span>
                    <span className="text-[0.9375rem] text-mist">{t.order.statuses[order.status]}</span>
                    <span className="num min-w-28 text-right text-2xl">{formatMdl(Number(order.total), locale)}</span>
                  </Link>
                </li>
              ))}
            </ul>
          ) : <div className="space-y-4"><p className="text-mist">{a.noOrders}. {a.noOrdersText}</p><Link href={`/${locale}/shop`} className="btn btn-primary">{t.common.toShop}</Link></div>}
        </section>
        <section aria-labelledby="addresses" className="border-t border-line pt-8"><h2 id="addresses" className={heading}>{a.addresses}</h2><Addresses addresses={addresses ?? []} regions={regionOptions(locale)} /></section>
        {profile && <section aria-labelledby="profile" className="border-t border-line pt-8"><h2 id="profile" className={heading}>{a.profile}</h2><ProfileForm profile={profile} /></section>}
        {!!reviews?.length && (
          <section aria-labelledby="my-reviews" className="border-t border-line pt-8">
            <h2 id="my-reviews" className={heading}>{t.reviews.title}</h2>
            <ul className="divide-y divide-line border-y border-line">
              {reviews.map((r) => <li key={r.product_id} className="flex flex-wrap items-center gap-x-6 gap-y-2 py-4"><Stars value={r.rating} label={fill(t.reviews.average, { n: r.rating })} /><p className="mr-auto font-medium">{pick(r.products?.name as I18nText | undefined, locale)}{r.title && <span className="font-normal text-mist">: {r.title}</span>}</p><p className="text-sm text-fog">{t.reviews[r.status]}</p></li>)}
            </ul>
          </section>
        )}
      </div>
    </>
  );
}
