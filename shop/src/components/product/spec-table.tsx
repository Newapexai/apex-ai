import type { SpecRow } from "@/lib/catalog/specs";

export function SpecTable({ rows, notPublished }: { rows: SpecRow[]; notPublished: string }) {
  return (
    <dl className="border-t border-line">
      {rows.map((row) => (
        <div key={row.key} className="flex items-baseline justify-between gap-6 border-b border-line py-3">
          <dt className="text-[0.9375rem] text-mist">{row.label}</dt>
          <dd className={`text-right ${row.value === null ? "text-sm text-fog" : "font-medium"}`}>{row.value ?? notPublished}</dd>
        </div>
      ))}
    </dl>
  );
}
