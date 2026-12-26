import type { Locale } from "@/i18n/config";

const NBSP = "\u00a0";

/** 13900 → "13 900", with a decimal part only when there is one. */
export function formatNumber(value: number, locale: Locale, maxDecimals = 2): string {
  const rounded = Number(value.toFixed(maxDecimals));
  const [whole, decimals] = Math.abs(rounded).toString().split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, NBSP);
  const mark = locale === "en" ? "." : ",";
  return (rounded < 0 ? "−" : "") + grouped + (decimals ? mark + decimals : "");
}

export const formatMdl = (value: number, locale: Locale) =>
  `${formatNumber(value, locale).replace(/([.,]\d)$/, "$10")}${NBSP}MDL`;

/** Euro prices are a guide, so larger amounts are shown without cents. */
export function formatEur(mdl: number, rate: number, locale: Locale): string {
  const eur = mdl / rate;
  const text = eur >= 100 || eur === 0 ? formatNumber(Math.round(eur), locale) : eur.toFixed(2).replace(".", locale === "en" ? "." : ",");
  return `${text}${NBSP}€`;
}

export const formatMoney = (mdl: number, currency: "MDL" | "EUR", rate: number, locale: Locale) =>
  currency === "EUR" ? formatEur(mdl, rate, locale) : formatMdl(mdl, locale);

const dateLocale = { ro: "ro-MD", ru: "ru-MD", en: "en-GB" } as const;

export const formatDate = (iso: string, locale: Locale) =>
  new Intl.DateTimeFormat(dateLocale[locale], { day: "numeric", month: "long", year: "numeric", timeZone: "Europe/Chisinau" }).format(new Date(iso));

export const formatDateTime = (iso: string, locale: Locale) =>
  new Intl.DateTimeFormat(dateLocale[locale], {
    day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Chisinau",
  }).format(new Date(iso));
