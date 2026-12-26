"use client";

import { GitCompareArrows, Heart, ShoppingBag } from "lucide-react";
import Link from "next/link";
import { useI18n } from "@/i18n/client";
import { useCart, useCompare, useWishlist } from "@/lib/client/store";

const kinds = {
  cart: { icon: ShoppingBag, href: "/cart" },
  wishlist: { icon: Heart, href: "/wishlist" },
  compare: { icon: GitCompareArrows, href: "/compare" },
} as const;

export function CounterLink({ kind, className }: { kind: keyof typeof kinds; className?: string }) {
  const { t, locale } = useI18n();
  const items = useCart();
  const wishes = useWishlist();
  const compared = useCompare();
  const count = kind === "cart" ? items.reduce((sum, item) => sum + item.quantity, 0) : kind === "wishlist" ? wishes.length : compared.length;
  const { icon: Icon, href } = kinds[kind];
  return (
    <Link href={`/${locale}${href}${kind === "compare" && count ? `?p=${compared.join(",")}` : ""}`} className={className} aria-label={count ? `${t.nav[kind]}: ${count}` : t.nav[kind]}>
      <Icon className="size-[1.35rem]" aria-hidden />
      {count > 0 && (
        <span aria-hidden className="absolute top-1 right-0.5 grid h-[1.125rem] min-w-[1.125rem] place-items-center rounded-full bg-white px-1 text-[0.6875rem] leading-none font-bold text-ink">
          {count > 99 ? "99+" : count}
        </span>
      )}
    </Link>
  );
}
