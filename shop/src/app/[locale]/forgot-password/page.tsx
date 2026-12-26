import type { Metadata } from "next";
import { ForgotForm } from "@/components/account/auth-forms";
import { PageHead } from "@/components/ui/page-head";
import { ResetOnLeave } from "@/components/ui/reset-on-leave";
import { getDictionary } from "@/i18n";
import type { Locale } from "@/i18n/config";
import { pageMeta } from "@/lib/seo";

export async function generateMetadata({ params }: PageProps<"/[locale]/forgot-password">): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  return pageMeta(locale, "/forgot-password", { title: getDictionary(locale).auth.forgotTitle, index: false });
}

export default async function ForgotPasswordPage({ params }: PageProps<"/[locale]/forgot-password">) {
  const locale = (await params).locale as Locale;
  const a = getDictionary(locale).auth;
  return (
    <div className="shell">
      <div className="mx-auto max-w-md">
        <PageHead title={a.forgotTitle} text={a.forgotText} />
        <ResetOnLeave><ForgotForm /></ResetOnLeave>
      </div>
    </div>
  );
}
