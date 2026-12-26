"use client";

import { MailCheck } from "lucide-react";
import Link from "next/link";
import { useActionState } from "react";
import { ActionForm } from "@/components/ui/action-form";
import { Field } from "@/components/ui/field";
import { Submit } from "@/components/ui/submit";
import { useI18n } from "@/i18n/client";
import { fill } from "@/i18n/config";
import { type AuthState, forgotPassword, resetPassword, signIn, signUp } from "@/lib/actions/auth";

const start: AuthState = {};
const layout = "space-y-5";

function Problem({ error }: { error?: AuthState["error"] }) {
  const { t } = useI18n();
  return error ? <p role="alert" className="rounded-md border border-signal p-3 text-[0.9375rem]">{t.auth.errors[error]}</p> : null;
}
function Sent({ title, text }: { title: string; text: string }) {
  return (
    <div role="status" className="space-y-3">
      <MailCheck className="size-8" aria-hidden />
      <h2 className="text-3xl">{title}</h2>
      <p className="text-mist">{text}</p>
    </div>
  );
}

export function LoginForm({ next, notice }: { next: string; notice?: string }) {
  const { t, locale } = useI18n();
  const a = t.auth;
  const [state, action] = useActionState(signIn.bind(null, locale, next), start);
  const query = next === "/account" ? "" : `?next=${encodeURIComponent(next)}`;
  return (
    <ActionForm action={action} className={layout}>
      {notice && !state.error && <p role="status" className="rounded-md bg-slate p-3 text-[0.9375rem]">{notice}</p>}
      <Problem error={state.error} />
      <Field label={a.email} name="email" type="email" autoComplete="username" required />
      <Field label={a.password} name="password" type="password" autoComplete="current-password" required />
      <Submit className="btn btn-primary w-full">{a.login}</Submit>
      <p className="flex flex-wrap justify-between gap-x-6 gap-y-2 text-[0.9375rem] text-mist">
        <Link href={`/${locale}/forgot-password`} className="link">{a.forgot}</Link>
        <span>{a.noAccount} <Link href={`/${locale}/register${query}`} className="link text-white">{a.register}</Link></span>
      </p>
    </ActionForm>
  );
}

export function RegisterForm({ next }: { next: string }) {
  const { t, locale } = useI18n();
  const a = t.auth;
  const [state, action] = useActionState(signUp.bind(null, locale, next), start);
  if (state.sentTo) return <Sent title={a.checkEmail} text={fill(a.checkEmailText, { email: state.sentTo })} />;
  return (
    <ActionForm action={action} className={layout}>
      <Problem error={state.error} />
      <Field label={a.name} name="name" autoComplete="name" required minLength={2} maxLength={120} />
      <Field label={a.email} name="email" type="email" autoComplete="username" required />
      <Field label={a.password} name="password" type="password" autoComplete="new-password" required minLength={8} maxLength={72} hint={a.passwordHint} />
      <Submit className="btn btn-primary w-full">{a.register}</Submit>
      <p className="text-sm text-fog">{a.guestOrders}</p>
      <p className="text-[0.9375rem] text-mist">{a.hasAccount} <Link href={`/${locale}/login`} className="link text-white">{a.login}</Link></p>
    </ActionForm>
  );
}

export function ForgotForm() {
  const { t, locale } = useI18n();
  const a = t.auth;
  const [state, action] = useActionState(forgotPassword.bind(null, locale), start);
  if (state.sentTo) return <Sent title={a.checkEmail} text={a.linkSent} />;
  return (
    <ActionForm action={action} className={layout}>
      <Problem error={state.error} />
      <Field label={a.email} name="email" type="email" autoComplete="username" required />
      <Submit className="btn btn-primary w-full">{a.sendLink}</Submit>
    </ActionForm>
  );
}

export function ResetForm() {
  const { t, locale } = useI18n();
  const a = t.auth;
  const [state, action] = useActionState(resetPassword.bind(null, locale), start);
  return (
    <ActionForm action={action} className={layout}>
      <Problem error={state.error} />
      <Field label={a.newPassword} name="password" type="password" autoComplete="new-password" required minLength={8} maxLength={72} hint={a.passwordHint} />
      <Submit className="btn btn-primary w-full">{a.savePassword}</Submit>
    </ActionForm>
  );
}
