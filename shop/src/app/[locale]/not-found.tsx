import Link from "next/link";
import { locale as getLocale } from "next/root-params";
import { PageHead } from "@/components/ui/page-head";
import { getDictionary } from "@/i18n";
import { defaultLocale, isLocale } from "@/i18n/config";

export default async function NotFound() {
  const value = await getLocale();
  const locale = isLocale(value) ? value : defaultLocale;
  const t = getDictionary(locale).common;
  return <div className="shell pb-10"><PageHead title={t.notFound} text={t.notFoundText}><Link href={`/${locale}/shop`} className="btn btn-primary mt-8">{t.toShop}</Link></PageHead></div>;
}
