"use client";

import { useActionState } from "react";
import { ActionForm } from "@/components/ui/action-form";
import { Field } from "@/components/ui/field";
import { Submit } from "@/components/ui/submit";
import { useI18n } from "@/i18n/client";
import { trackOrder } from "@/lib/actions/checkout";

export function TrackForm() {
  const { t, locale } = useI18n();
  const [state, action] = useActionState(trackOrder.bind(null, locale), {});
  return (
    <ActionForm action={action} className="grid max-w-xl gap-5 border-t border-line pt-8">
      <Field label={t.track.number} name="number" required maxLength={20} placeholder="C1001" autoComplete="off" />
      <Field label={t.auth.email} name="email" type="email" required autoComplete="email" />
      {state.error && <p role="alert" className="text-signal">{state.error === "not_found" ? t.track.notFound : t.checkout.errors.rate_limited}</p>}
      <div><Submit>{t.track.submit}</Submit></div>
    </ActionForm>
  );
}
