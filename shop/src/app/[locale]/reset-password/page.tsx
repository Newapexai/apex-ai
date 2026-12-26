import type { Metadata } from "next";
import { ResetForm } from "@/components/account/auth-forms";
import { PageHead } from "@/components/ui/page-head";
import { ResetOnLeave } from "@/components/ui/reset-on-leave";
import { getDictionary } from "@/i18n";
import type { Locale } from "@/i18n/config";
import { pageMeta } from "@/lib/seo";

export async function generateMetadata({ params }: PageProps<"/[locale]/reset-password">): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  return pageMeta(locale, "/reset-password", { title: getDictionary(locale).auth.resetTitle, index: false });
}

export default async function ResetPasswordPage({ params }: PageProps<"/[locale]/reset-password">) {
  const locale = (await params).locale as Locale;
  const a = getDictionary(locale).auth;
  return (
    <div className="shell">
      <div className="mx-auto max-w-md">
        <PageHead title={a.resetTitle} />
        <ResetOnLeave><ResetForm /></ResetOnLeave>
      </div>
    </div>
  );
}
