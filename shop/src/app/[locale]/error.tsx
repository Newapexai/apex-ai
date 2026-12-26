"use client";

import { PageHead } from "@/components/ui/page-head";
import { useI18n } from "@/i18n/client";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  const { t } = useI18n();
  return <div className="shell pb-10" role="alert"><PageHead title={t.common.error} text={t.common.errorText}><button type="button" onClick={reset} className="btn btn-primary mt-8">{t.common.retry}</button></PageHead></div>;
}
