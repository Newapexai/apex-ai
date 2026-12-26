"use client";

import { GitCompareArrows, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense } from "react";
import { useI18n } from "@/i18n/client";
import { plural } from "@/i18n/config";
import { compare, useCompare } from "@/lib/client/store";

function Bar() {
  const { t, locale } = useI18n();
  const slugs = useCompare();
  const [, , page] = usePathname().split("/");
  if (!slugs.length || !["shop", "product", "wishlist"].includes(page)) return null;
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-4 z-30 flex px-4 pr-20 sm:justify-center sm:px-20">
      <div className="animate-rise pointer-events-auto flex items-center gap-1 rounded-lg border border-line-strong bg-steel py-1.5 pr-1.5 pl-4 shadow-[0_12px_40px_rgb(0_0_0/0.6)]">
        <GitCompareArrows className="size-5 shrink-0 text-mist" aria-hidden />
        <p className="px-2 text-sm">{plural(t.compare.bar, slugs.length, locale)}</p>
        <Link href={`/${locale}/compare?p=${slugs.join(",")}`} className="btn btn-primary px-4">{t.compare.open}</Link>
        <button type="button" onClick={compare.clear} aria-label={t.compare.clear} className="grid size-11 shrink-0 place-items-center rounded-md hover:bg-white/8">
          <X className="size-4" aria-hidden />
        </button>
      </div>
    </div>
  );
}
export const CompareBar = () => <Suspense><Bar /></Suspense>;
