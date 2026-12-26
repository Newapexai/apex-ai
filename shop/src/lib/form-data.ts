import { z } from "zod";
import type { I18nText } from "@/i18n/config";

/** Reads name.ro, name.ru and name.en. null when the Romanian text is empty, because the shop falls back to it. */
export function formI18n(form: FormData, name: string): I18nText | null {
  const read = (locale: string) => String(form.get(`${name}.${locale}`) ?? "").trim().replaceAll("\r\n", "\n");
  const ro = read("ro");
  if (!ro) return null;
  const [ru, en] = [read("ru"), read("en")];
  return { ro, ...(ru && { ru }), ...(en && { en }) };
}

/** An empty number field means "not given", which is not zero. */
export const optionalNumber = z.string().trim().transform((text, ctx) => {
  if (!text) return null;
  const n = Number(text.replace(",", "."));
  if (!Number.isFinite(n) || n < 0) {
    ctx.addIssue({ code: "custom" });
    return z.NEVER;
  }
  return n;
});
