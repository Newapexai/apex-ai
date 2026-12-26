"use client";

import { Search, X } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { Money } from "@/components/ui/price";
import { fill } from "@/i18n/config";
import { useI18n } from "@/i18n/client";

export type Suggestion = { slug: string; name: string; kind: string; price: number; image: string | null; fit: "contain" | "cover" };

export function SearchDialog({ children, className }: { children: React.ReactNode; className?: string }) {
  const { t, locale, eurRate } = useI18n();
  const router = useRouter();
  const dialog = useRef<HTMLDialogElement>(null);
  const [query, setQuery] = useState("");
  const [found, setFound] = useState<{ query: string; products: Suggestion[] } | null>(null);
  const id = useId();
  const term = query.trim();

  useEffect(() => {
    if (term.length < 2) return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const response = await fetch(`/api/search?l=${locale}&q=${encodeURIComponent(term)}`, { signal: controller.signal });
        if (response.ok) setFound({ query: term, products: await response.json() });
      } catch {
        // Aborted or offline: pressing Enter still opens the full results page.
      }
    }, 150);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [term, locale]);

  const close = () => dialog.current?.close();
  const products = term.length < 2 ? [] : (found?.products ?? []);

  return (
    <>
      <button type="button" className={className} aria-haspopup="dialog" aria-label={t.nav.search} onClick={() => dialog.current?.showModal()}>
        {children}
      </button>
      <dialog
        ref={dialog}
        aria-label={t.nav.search}
        onClick={(event) => event.target === event.currentTarget && close()}
        className="mx-auto mt-0 max-h-dvh w-full max-w-3xl bg-transparent p-0 sm:mt-20 sm:px-4"
      >
        <div className="border border-line bg-coal sm:rounded-lg">
          <form
            role="search"
            className="flex items-center gap-2 border-b border-line pr-2 pl-4"
            onSubmit={(event) => {
              event.preventDefault();
              close();
              router.push(`/${locale}/shop${term ? `?q=${encodeURIComponent(term)}` : ""}`);
            }}
          >
            <Search className="size-5 shrink-0 text-fog" aria-hidden />
            <label htmlFor={id} className="sr-only">{t.nav.search}</label>
            <input
              id={id}
              type="search"
              autoComplete="off"
              enterKeyHint="search"
              autoFocus
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder={t.shop.searchPlaceholder}
              className="h-16 min-w-0 flex-1 bg-transparent text-lg outline-none placeholder:text-fog [&::-webkit-search-cancel-button]:hidden"
            />
            <button type="button" onClick={close} aria-label={t.nav.close} className="grid size-11 place-items-center rounded-md hover:bg-white/8">
              <X className="size-5" aria-hidden />
            </button>
          </form>
          <p role="status" className="sr-only">{found && term.length >= 2 ? `${t.shop.suggestions}: ${products.length}` : ""}</p>
          {products.length > 0 && (
            <ul className="max-h-[60dvh] overflow-y-auto p-2">
              {products.map((product) => (
                <li key={product.slug}>
                  <Link href={`/${locale}/product/${product.slug}`} onClick={close} className="flex items-center gap-4 rounded-md p-2 hover:bg-white/8 focus-visible:-outline-offset-2">
                    <span className="studio relative size-14 shrink-0 overflow-hidden rounded-md">
                      {product.image && <Image src={product.image} alt="" fill sizes="56px" className={product.fit === "cover" ? "object-cover" : "object-contain p-1 mix-blend-multiply"} />}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-medium">{product.name}</span>
                      <span className="block text-sm text-fog">{product.kind}</span>
                    </span>
                    <span className="num text-lg"><Money value={product.price} rate={eurRate} locale={locale} /></span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
          {term.length >= 2 && (
            <Link href={`/${locale}/shop?q=${encodeURIComponent(term)}`} onClick={close} className="flex min-h-12 items-center border-t border-line px-4 text-[0.9375rem] text-mist hover:bg-white/5 hover:text-white">
              {found?.query === term && products.length === 0 ? t.shop.noResults : fill(t.shop.searchAll, { q: term })}
            </Link>
          )}
        </div>
      </dialog>
    </>
  );
}
