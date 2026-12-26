import { Search, UserRound } from "lucide-react";
import Link from "next/link";
import { locale as getLocale } from "next/root-params";
import { getDictionary } from "@/i18n";
import { type Locale, pick } from "@/i18n/config";
import { getSettings } from "@/lib/settings";
import { CounterLink } from "./counters";
import { menu } from "./links";
import { Logo } from "./logo";
import { MobileNav } from "./mobile-nav";
import { CurrencySwitch, LanguageSwitch } from "./preferences";
import { SearchDialog } from "./search-dialog";

const icon = "relative grid size-11 place-items-center rounded-md text-paper transition-colors hover:bg-white/8";

export async function Header() {
  const locale = (await getLocale()) as Locale;
  const t = getDictionary(locale);
  const { store, commerce, announcement } = await getSettings();
  const notice = commerce.demo_mode ? t.demo.banner : announcement.is_active ? pick(announcement.text, locale) : "";
  return (
    <>
      <a href="#main" className="btn btn-primary fixed top-2 left-2 z-[60] -translate-y-20 focus:translate-y-0">{t.nav.skip}</a>
      <div className="border-b border-line bg-slate text-sm">
        <div className="shell flex min-h-9 items-center justify-between gap-6">
          <p className={`py-1.5 text-mist ${notice ? "" : "max-lg:hidden"}`}>{notice || `${t.home.factDelivery}. ${t.home.factPickup}.`}</p>
          <div className="-mr-2 hidden items-center gap-3 lg:flex">
            <LanguageSwitch />
            <CurrencySwitch />
          </div>
        </div>
      </div>
      <header className="sticky top-0 z-40 border-b border-line bg-ink/90 backdrop-blur-md">
        <div className="shell flex h-16 items-center gap-2 lg:h-[4.5rem]">
          <Link href={`/${locale}`} className="mr-auto rounded-sm lg:mr-8" aria-label={`${store.name}, ${t.nav.home}`}><Logo name={store.name} /></Link>
          <nav aria-label={t.nav.main} className="mr-auto hidden lg:block">
            <ul className="flex">
              {[...menu.map((item) => ({ href: item.href, label: t.nav[item.key] })), { href: "/shop?sale=1", label: t.nav.offers }].map((item) => (
                <li key={item.href}>
                  <Link href={`/${locale}${item.href}`} className="group relative flex h-[4.5rem] items-center px-3 text-[0.9375rem] font-medium text-mist transition-colors hover:text-white xl:px-4">
                    {item.label}
                    <span aria-hidden className="absolute inset-x-3 bottom-0 h-0.5 origin-left scale-x-0 bg-signal transition-transform duration-300 ease-out group-hover:scale-x-100 xl:inset-x-4" />
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
          <div className="-mr-2 flex">
            <SearchDialog className={icon}><Search className="size-[1.35rem]" aria-hidden /></SearchDialog>
            <Link href={`/${locale}/account`} className={`${icon} max-lg:hidden`} aria-label={t.nav.account}><UserRound className="size-[1.35rem]" aria-hidden /></Link>
            <CounterLink kind="compare" className={`${icon} max-sm:hidden`} />
            <CounterLink kind="wishlist" className={icon} />
            <CounterLink kind="cart" className={icon} />
            <MobileNav className={`${icon} lg:hidden`} />
          </div>
        </div>
      </header>
    </>
  );
}
