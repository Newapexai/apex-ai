export const locales = ["ro", "ru", "en"] as const;
export type Locale = (typeof locales)[number];
export const defaultLocale: Locale = "ro";
export const localeNames: Record<Locale, string> = { ro: "Română", ru: "Русский", en: "English" };
export const isLocale = (value: string | undefined): value is Locale => locales.includes(value as Locale);

/** Text stored in the database in all three languages. Romanian is always present. */
export type I18nText = { ro: string; ru?: string; en?: string };

export function pick(text: I18nText | null | undefined, locale: Locale): string {
  return text?.[locale] || text?.ro || "";
}

/** Fills {placeholders} in a message. */
export function fill(message: string, values: Record<string, string | number>): string {
  return message.replace(/\{(\w+)\}/g, (match, key: string) => (key in values ? String(values[key]) : match));
}

export type Plural = { one: string; few?: string; many?: string; other: string };

/** Romanian and Russian have three plural forms; Intl knows the rules. */
export function plural(forms: Plural, count: number, locale: Locale): string {
  const rule = new Intl.PluralRules(locale).select(count);
  const form = forms[rule as keyof Plural] ?? forms.other;
  return fill(form, { n: count });
}
