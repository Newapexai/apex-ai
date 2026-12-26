"use client";

import { ArrowRight, Menu, X } from "lucide-react";
import Link from "next/link";
import { useRef } from "react";
import { useI18n } from "@/i18n/client";
import { menu } from "./links";
import { CurrencySwitch, LanguageSwitch } from "./preferences";

export function MobileNav({ className }: { className?: string }) {
  const { t, locale } = useI18n();
  const dialog = useRef<HTMLDialogElement>(null);
  const close = () => dialog.current?.close();
  const more = [
    { href: "/account", label: t.nav.account },
    { href: "/wishlist", label: t.nav.wishlist },
    { href: "/compare", label: t.nav.compare },
    { href: "/track", label: t.track.title },
    { href: "/contact", label: t.contact.title },
  ];
  return (
    <>
      <button type="button" className={className} aria-haspopup="dialog" aria-label={t.nav.menu} onClick={() => dialog.current?.showModal()}>
        <Menu className="size-6" aria-hidden />
      </button>
      <dialog
        ref={dialog}
        aria-label={t.nav.main}
        onClick={(event) => event.target === event.currentTarget && close()}
        className="mr-0 ml-auto h-dvh max-h-none w-full max-w-md border-l border-line bg-ink open:animate-fade"
      >
        <div className="flex min-h-full flex-col px-5 pt-3 pb-6">
          <button type="button" onClick={close} aria-label={t.nav.close} className="-mr-2 grid size-12 place-items-center self-end rounded-md hover:bg-white/8">
            <X className="size-6" aria-hidden />
          </button>
          <nav aria-label={t.nav.main}>
            <ul>
              {[...menu.map((item) => ({ href: item.href, label: t.nav[item.key] })), { href: "/shop?sale=1", label: t.nav.offers }].map((item) => (
                <li key={item.href} className="border-b border-line">
                  <Link href={`/${locale}${item.href}`} onClick={close} className="group flex items-center justify-between py-3.5">
                    <span className="font-display text-4xl font-bold">{item.label}</span>
                    <ArrowRight className="size-5 text-fog transition-transform group-hover:translate-x-1" aria-hidden />
                  </Link>
                </li>
              ))}
            </ul>
            <ul className="mt-5 grid grid-cols-2 gap-x-4">
              {more.map((item) => (
                <li key={item.href}>
                  <Link href={`/${locale}${item.href}`} onClick={close} className="flex min-h-11 items-center text-mist hover:text-white">{item.label}</Link>
                </li>
              ))}
            </ul>
          </nav>
          <div className="mt-auto -ml-2 flex justify-between pt-6">
            <LanguageSwitch />
            <CurrencySwitch />
          </div>
        </div>
      </dialog>
    </>
  );
}
