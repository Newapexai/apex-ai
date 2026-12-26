"use client";

import { useActionState } from "react";
import { ActionForm } from "@/components/ui/action-form";
import { Field } from "@/components/ui/field";
import { Submit } from "@/components/ui/submit";
import { useI18n } from "@/i18n/client";
import { fill } from "@/i18n/config";
import { sendMessage } from "@/lib/actions/contact";

export function ContactForm() {
  const c = useI18n().t.contact;
  const [state, action] = useActionState(sendMessage, {});
  if (state.sentTo) return <p role="status" className="rounded-lg border border-line-strong p-6 text-lg">{fill(c.sent, { email: state.sentTo })}</p>;
  return (
    <ActionForm action={action} className="grid gap-5 sm:grid-cols-2">
      <Field label={c.name} name="name" autoComplete="name" required minLength={2} maxLength={120} />
      <Field label={c.email} name="email" type="email" autoComplete="email" required maxLength={254} />
      <Field label={c.phone} name="phone" type="tel" autoComplete="tel" maxLength={32} className="sm:col-span-2" />
      <Field label={c.message} name="message" multiline required minLength={5} maxLength={4000} className="sm:col-span-2" />
      <div aria-hidden className="absolute -left-[9999px]"><label>Website<input name="website" tabIndex={-1} autoComplete="off" defaultValue="" /></label></div>
      {state.error && <p role="alert" className="text-signal sm:col-span-2">{c.errors[state.error]}</p>}
      <div className="sm:col-span-2"><Submit>{c.send}</Submit></div>
    </ActionForm>
  );
}
