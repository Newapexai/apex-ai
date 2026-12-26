import type { Locale } from "@/i18n/config";
import { formatEur, formatMdl } from "@/lib/format";

/** Both currencies are in the page; CSS shows the one the visitor chose, without a reload or a flash. */
export function Money({ value, rate, locale }: { value: number; rate: number; locale: Locale }) {
  return (
    <>
      <span className="cur-mdl whitespace-nowrap">{formatMdl(value, locale)}</span>
      <span className="cur-eur whitespace-nowrap">{formatEur(value, rate, locale)}</span>
    </>
  );
}
