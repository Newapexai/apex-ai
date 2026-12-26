import type { Metadata } from "next";
import { Suspense } from "react";
import { LoginForm } from "@/components/account/auth-forms";
import { PageHead } from "@/components/ui/page-head";
import { ResetOnLeave } from "@/components/ui/reset-on-leave";
import { getDictionary } from "@/i18n";
import type { Locale } from "@/i18n/config";
import { innerPath } from "@/lib/safe-path";
import { pageMeta } from "@/lib/seo";

export async function generateMetadata({ params }: PageProps<"/[locale]/login">): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  return pageMeta(locale, "/login", { title: getDictionary(locale).auth.loginTitle, index: false });
}

export default async function LoginPage({ params, searchParams }: PageProps<"/[locale]/login">) {
  const locale = (await params).locale as Locale;
  const a = getDictionary(locale).auth;
  return (
    <div className="shell">
      <div className="mx-auto max-w-md">
        <PageHead title={a.loginTitle} />
        <Suspense fallback={<div aria-hidden className="h-96" />}><Form searchParams={searchParams} locale={locale} /></Suspense>
      </div>
    </div>
  );
}

async function Form({ searchParams, locale }: { searchParams: PageProps<"/[locale]/login">["searchParams"]; locale: Locale }) {
  const query = await searchParams;
  const a = getDictionary(locale).auth;
  return <ResetOnLeave><LoginForm next={innerPath(query.next)} notice={query.confirmed ? a.confirmed : query.invalid ? a.linkInvalid : undefined} /></ResetOnLeave>;
}
