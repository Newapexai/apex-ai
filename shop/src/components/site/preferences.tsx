"use client";

import { usePathname } from "next/navigation";
import { Suspense, useSyncExternalStore } from "react";
import { useI18n } from "@/i18n/client";
import { localeNames, locales } from "@/i18n/config";

export type Currency = "MDL" | "EUR";

function subscribe(listener: () => void) {
  const observer = new MutationObserver(listener);
  observer.observe(document.documentElement, { attributeFilter: ["data-currency"] });
  return () => observer.disconnect();
}
export const useCurrency = (): Currency =>
  useSyncExternalStore(subscribe, () => (document.documentElement.dataset.currency === "EUR" ? "EUR" : "MDL"), () => "MDL");

export function CurrencySwitch() {
  const { t } = useI18n();
  const currency = useCurrency();
  const choose = (next: Currency) => {
    document.documentElement.dataset.currency = next;
    try {
      localStorage.setItem("shop.currency", next);
    } catch {}
  };
  return (
    <div role="group" aria-label={t.nav.currency} className="flex">
      {(["MDL", "EUR"] as const).map((option) => (
        <button
          key={option}
          type="button"
          aria-pressed={currency === option}
          onClick={() => choose(option)}
          className="min-h-11 px-2 text-sm text-fog transition-colors hover:text-white aria-pressed:text-white aria-pressed:underline aria-pressed:decoration-signal aria-pressed:decoration-2 aria-pressed:underline-offset-6 lg:min-h-9"
        >
          {option}
        </button>
      ))}
    </div>
  );
}

function Languages({ pathname }: { pathname: string }) {
  const { t, locale } = useI18n();
  return (
    <div role="group" aria-label={t.nav.language} className="flex">
      {locales.map((option) => (
        <a
          key={option}
          href={pathname.replace(/^\/\w\w(?=\/|$)/, `/${option}`)}
          hrefLang={option}
          lang={option}
          aria-label={localeNames[option]}
          aria-current={option === locale ? "true" : undefined}
          onClick={(event) => {
            document.cookie = `locale=${option}; path=/; max-age=31536000; samesite=lax`;
            // The same page with the same filters, in the other language.
            event.currentTarget.search = window.location.search;
          }}
          className="inline-flex min-h-11 items-center px-2 text-sm text-fog uppercase transition-colors hover:text-white aria-[current]:text-white aria-[current]:underline aria-[current]:decoration-signal aria-[current]:decoration-2 aria-[current]:underline-offset-6 lg:min-h-9"
        >
          {option}
        </a>
      ))}
    </div>
  );
}
function CurrentLanguages() {
  return <Languages pathname={usePathname()} />;
}
export function LanguageSwitch() {
  const { locale } = useI18n();
  return (
    <Suspense fallback={<Languages pathname={`/${locale}`} />}>
      <CurrentLanguages />
    </Suspense>
  );
}
