import { z } from "zod";

const line = z.string().trim().max(300);
const link = z.union([z.literal(""), z.url({ protocol: /^https$/ }).max(500)]);
export const i18nRequired = z.object({ ro: z.string().trim().min(1).max(20000), ru: z.string().trim().max(20000).default(""), en: z.string().trim().max(20000).default("") });
export const i18nOptional = z.object({ ro: z.string().trim().max(20000).default(""), ru: z.string().trim().max(20000).default(""), en: z.string().trim().max(20000).default("") });
/** A path on this site, or an uploaded file. */
const imagePath = z.string().trim().max(500).regex(/^(\/|https:\/\/|http:\/\/(127\.0\.0\.1|localhost))/);
const innerPath = z.string().trim().max(300).regex(/^\/(?!\/)/);

export const settingSchemas = {
  store: z.object({
    name: line.min(1).max(60), legal_name: line, idno: line.max(20), email: z.union([z.literal(""), z.email()]), phone: line.max(40), address: line,
    pickup_address: line, hours: i18nOptional, map_url: link, facebook: link, instagram: link, telegram: link,
  }),
  commerce: z.object({
    eur_rate: z.number().min(1).max(100), eur_rate_date: z.string().max(10), demo_mode: z.boolean(), demo_checkout: z.boolean(), cod_enabled: z.boolean(),
    cod_max_mdl: z.number().positive().nullable(), pickup_enabled: z.boolean(), bank_transfer_enabled: z.boolean(), maib_enabled: z.boolean(),
  }),
  home: z.object({ title: i18nRequired, subtitle: i18nRequired, image_url: imagePath, cta_href: innerPath }),
  promo: z.object({ is_active: z.boolean(), title: i18nRequired, text: i18nRequired, code: line.max(32), href: innerPath }),
  announcement: z.object({ is_active: z.boolean(), text: i18nRequired }),
};
export const bankSchema = z.object({ beneficiary: line, iban: line.max(34), bank: line, bic: line.max(11) });

export type Settings = { [K in keyof typeof settingSchemas]: z.infer<(typeof settingSchemas)[K]> };

const same = (text: string) => ({ ro: text, ru: text, en: text });
export const defaults: Settings = {
  store: {
    name: "Curent", legal_name: "", idno: "", email: "", phone: "", address: "", pickup_address: "", hours: same(""), map_url: "", facebook: "",
    instagram: "", telegram: "",
  },
  commerce: {
    eur_rate: 19.9, eur_rate_date: "", demo_mode: false, demo_checkout: false, cod_enabled: false, cod_max_mdl: null, pickup_enabled: false,
    bank_transfer_enabled: false, maib_enabled: false,
  },
  home: { title: same("Curent"), subtitle: same("-"), image_url: "/hero/hero.webp", cta_href: "/shop" },
  promo: { is_active: false, title: same("-"), text: same("-"), code: "", href: "/shop" },
  announcement: { is_active: false, text: same("-") },
};
