"use client";

import { useId } from "react";
import type { I18nText } from "@/i18n/config";

type Base = { label: string; name: string; hint?: string; className?: string };

export function Text({ label, name, hint, className = "", ...input }: Base & Omit<React.ComponentProps<"input">, "name">) {
  const id = useId();
  return (
    <div className={className}>
      <label htmlFor={id} className="label">{label}</label>
      <input id={id} name={name} className="field" aria-describedby={hint ? `${id}-hint` : undefined} {...input} />
      {hint && <p id={`${id}-hint`} className="mt-1.5 text-sm text-fog">{hint}</p>}
    </div>
  );
}
export const Num = (props: Base & Omit<React.ComponentProps<"input">, "name">) => <Text type="number" step="any" min="0" inputMode="decimal" {...props} />;

export function Area({ label, name, hint, className = "", ...input }: Base & Omit<React.ComponentProps<"textarea">, "name">) {
  const id = useId();
  return (
    <div className={className}>
      <label htmlFor={id} className="label">{label}</label>
      <textarea id={id} name={name} rows={4} className="field" aria-describedby={hint ? `${id}-hint` : undefined} {...input} />
      {hint && <p id={`${id}-hint`} className="mt-1.5 text-sm text-fog">{hint}</p>}
    </div>
  );
}

export function Select({ label, name, hint, className = "", options, empty, ...input }: Base & { options: { value: string; label: string }[]; empty?: string } & Omit<React.ComponentProps<"select">, "name">) {
  const id = useId();
  return (
    <div className={className}>
      <label htmlFor={id} className="label">{label}</label>
      <select id={id} name={name} className="field" aria-describedby={hint ? `${id}-hint` : undefined} {...input}>
        {empty !== undefined && <option value="">{empty}</option>}
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
      {hint && <p id={`${id}-hint`} className="mt-1.5 text-sm text-fog">{hint}</p>}
    </div>
  );
}

export function Check({ label, name, hint, className = "", ...input }: Base & Omit<React.ComponentProps<"input">, "name">) {
  return (
    <label className={`flex items-start gap-3 py-1 ${className}`}>
      <input type="checkbox" name={name} className="check" {...input} />
      <span>{label}{hint && <span className="block text-sm text-fog">{hint}</span>}</span>
    </label>
  );
}

/** One text in the shop's three languages. Sends name.ro, name.ru and name.en; empty ones show Romanian in the shop. */
export function I18nFields({ label, name, value, multiline = false, rows = 4, required = false, hint, className = "" }: Base & { value?: I18nText | null; multiline?: boolean; rows?: number; required?: boolean }) {
  const id = useId();
  return (
    <fieldset className={className}>
      <legend className="label">{label}</legend>
      <div className={`grid gap-3 ${multiline ? "xl:grid-cols-3" : "md:grid-cols-3"}`}>
        {([["ro", "Romanian"], ["ru", "Russian"], ["en", "English"]] as const).map(([locale, language]) => {
          const shared = { id: `${id}-${locale}`, name: `${name}.${locale}`, lang: locale, defaultValue: value?.[locale] ?? "", required: required && locale === "ro", className: "field" };
          return (
            <div key={locale}>
              <label htmlFor={shared.id} className="mb-1 block text-xs text-fog">{language}</label>
              {multiline ? <textarea rows={rows} {...shared} /> : <input {...shared} />}
            </div>
          );
        })}
      </div>
      {hint && <p className="mt-1.5 text-sm text-fog">{hint}</p>}
    </fieldset>
  );
}
