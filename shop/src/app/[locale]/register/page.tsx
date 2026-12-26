import type { Metadata } from "next";
import { Suspense } from "react";
import { RegisterForm } from "@/components/account/auth-forms";
import { PageHead } from "@/components/ui/page-head";
import { ResetOnLeave } from "@/components/ui/reset-on-leave";
import { getDictionary } from "@/i18n";
import type { Locale } from "@/i18n/config";
import { innerPath } from "@/lib/safe-path";
import { pageMeta } from "@/lib/seo";

export async function generateMetadata({ params }: PageProps<"/[locale]/register">): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  return pageMeta(locale, "/register", { title: getDictionary(locale).auth.registerTitle, index: false });
}

export default async function RegisterPage({ params, searchParams }: PageProps<"/[locale]/register">) {
  const locale = (await params).locale as Locale;
  const a = getDictionary(locale).auth;
  return (
    <div className="shell">
      <div className="mx-auto max-w-md">
        <PageHead title={a.registerTitle} />
        <Suspense fallback={<div aria-hidden className="h-[28rem]" />}><Form searchParams={searchParams} locale={locale} /></Suspense>
      </div>
    </div>
  );
}

async function Form({ searchParams }: { searchParams: PageProps<"/[locale]/register">["searchParams"]; locale: Locale }) {
  return <ResetOnLeave><RegisterForm next={innerPath((await searchParams).next)} /></ResetOnLeave>;
}
