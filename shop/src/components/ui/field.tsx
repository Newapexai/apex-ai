"use client";

import { useId } from "react";

type Props = { label: string; name: string; error?: string; hint?: string; multiline?: boolean } & Omit<React.ComponentProps<"input">, "name">;

/** Label, input, hint and error tied together for screen readers. */
export function Field({ label, name, error, hint, multiline, className = "", ...input }: Props) {
  const id = useId();
  const described = [error && `${id}-error`, hint && `${id}-hint`].filter(Boolean).join(" ") || undefined;
  const shared = { id, name, className: "field", "aria-invalid": error ? true : undefined, "aria-describedby": described } as const;
  return (
    <div className={className}>
      <label htmlFor={id} className="label">{label}</label>
      {multiline ? <textarea {...shared} {...(input as unknown as React.ComponentProps<"textarea">)} rows={4} /> : <input {...shared} {...input} />}
      {error ? <p id={`${id}-error`} className="mt-1.5 text-sm text-signal">{error}</p> : hint && <p id={`${id}-hint`} className="mt-1.5 text-sm text-fog">{hint}</p>}
    </div>
  );
}
