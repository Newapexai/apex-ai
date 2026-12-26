"use client";

import { SlidersHorizontal, X } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { useOptimistic, useRef, useTransition } from "react";
import { useI18n } from "@/i18n/client";
import { plural } from "@/i18n/config";
import { type Facets, type Filters, noFilters, type Sort, sorts, toSearchParams } from "@/lib/catalog/filter";
import { formatMdl, formatNumber } from "@/lib/format";

const steps = { minRange: [30, 50, 80, 120], minPower: [350, 500, 1000, 2000, 5000], minSpeed: [25, 45, 60, 80], maxWeight: [18, 25, 35, 60] } as const;

/** Filters live in the address, so results can be shared, bookmarked and rendered on the server. */
export function ShopFrame({ filters: current, facets, total, children }: { filters: Filters; facets: Facets; total: number; children: React.ReactNode }) {
  const { t, locale } = useI18n();
  const router = useRouter();
  const pathname = usePathname();
  const [pending, startTransition] = useTransition();
  const [filters, setFilters] = useOptimistic(current);
  const sheet = useRef<HTMLDialogElement>(null);
  const s = t.shop;

  const apply = (change: Partial<Filters>) =>
    startTransition(() => {
      const next = { ...filters, ...change };
      setFilters(next);
      const query = toSearchParams(next);
      router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
    });
  const toggle = <T,>(list: T[], value: T) => (list.includes(value) ? list.filter((v) => v !== value) : [...list, value]);

  const unit = { minRange: t.specs.units.km, minPower: t.specs.units.w, minSpeed: t.specs.units.kmh, maxWeight: t.specs.units.kg };
  const flags = [["foldable", s.foldable], ["removable", s.removable], ["dualMotor", s.dualMotor]] as const;
  const chips: { label: string; clear: Partial<Filters> }[] = [
    ...filters.brands.map((slug) => ({ label: facets.brands.find((b) => b.slug === slug)?.name ?? slug, clear: { brands: filters.brands.filter((b) => b !== slug) } })),
    ...(filters.minPrice !== null ? [{ label: `${s.from} ${formatMdl(filters.minPrice, locale)}`, clear: { minPrice: null } }] : []),
    ...(filters.maxPrice !== null ? [{ label: `${s.to} ${formatMdl(filters.maxPrice, locale)}`, clear: { maxPrice: null } }] : []),
    ...(["minRange", "minPower", "minSpeed", "maxWeight"] as const).flatMap((key) =>
      filters[key] === null ? [] : [{ label: `${s[key]}: ${formatNumber(filters[key], locale)} ${unit[key]}`, clear: { [key]: null } }]),
    ...filters.suspension.map((v) => ({ label: `${s.suspension}: ${t.specs.suspensions[v].toLowerCase()}`, clear: { suspension: filters.suspension.filter((x) => x !== v) } })),
    ...filters.brakes.map((v) => ({ label: `${s.brakes}: ${t.specs.brakeKinds[v].toLowerCase()}`, clear: { brakes: filters.brakes.filter((x) => x !== v) } })),
    ...([...flags, ["inStock", s.inStock], ["onSale", s.onSale]] as const).flatMap(([key, label]) => (filters[key] ? [{ label, clear: { [key]: false } }] : [])),
  ];
  const clearAll = () => apply({ ...noFilters, q: filters.q, sort: filters.sort });

  const group = "border-b border-line py-5 [&>legend+*]:clear-both";
  // Floated, because browsers draw a legend on the border of its fieldset.
  const heading = "float-left w-full pb-2 text-[0.9375rem] font-semibold";
  const option = (key: string, label: string, checked: boolean, count: number, onChange: () => void) => (
    <label key={key} className={`flex min-h-10 items-center gap-3 text-[0.9375rem] ${count === 0 && !checked ? "text-fog" : "text-paper"}`}>
      <input type="checkbox" className="check" checked={checked} disabled={count === 0 && !checked} onChange={onChange} />
      <span className="flex-1">{label}</span>
      <span className="text-sm text-fog">{count}</span>
    </label>
  );

  /** Rendered twice, in the sidebar and in the phone sheet, so ids need a prefix. */
  const panel = (prefix: string) => (
    <div>
      {facets.brands.length > 1 && (
        <fieldset className={group}>
          <legend className={heading}>{s.brand}</legend>
          {facets.brands.map((b) => option(b.slug, b.name, filters.brands.includes(b.slug), b.count, () => apply({ brands: toggle(filters.brands, b.slug) })))}
        </fieldset>
      )}
      {facets.price && (
        <fieldset className={group}>
          <legend className={heading}>{s.price}, MDL</legend>
          <div className="grid grid-cols-2 gap-2">
            {(["minPrice", "maxPrice"] as const).map((key) => (
              <div key={key}>
                <label htmlFor={`${prefix}-${key}`} className="sr-only">{key === "minPrice" ? s.from : s.to}</label>
                <input
                  // Remounts with the new value when a chip clears it.
                  key={String(filters[key])}
                  id={`${prefix}-${key}`} type="number" inputMode="numeric" min={0} step={100} className="field"
                  placeholder={formatNumber(facets.price![key === "minPrice" ? "min" : "max"], locale)} defaultValue={filters[key] ?? ""}
                  onBlur={(event) => { const v = event.target.value === "" ? null : Math.max(0, Number(event.target.value)); if (v !== filters[key]) apply({ [key]: v }); }}
                  onKeyDown={(event) => event.key === "Enter" && event.currentTarget.blur()}
                />
              </div>
            ))}
          </div>
        </fieldset>
      )}
      {facets.hasVehicles && (
        <>
          <div className={`${group} space-y-3`}>
            {(["minRange", "minPower", "minSpeed", "maxWeight"] as const).map((key) => {
              const value = filters[key];
              const options = [...new Set([...steps[key], ...(value === null ? [] : [value])])].sort((a, b) => a - b);
              return (
                <div key={key}>
                  <label htmlFor={`${prefix}-${key}`} className="label">{s[key]}</label>
                  <select id={`${prefix}-${key}`} className="field" value={value ?? ""} onChange={(event) => apply({ [key]: event.target.value ? Number(event.target.value) : null })}>
                    <option value="">{s.any}</option>
                    {options.map((n) => <option key={n} value={n}>{formatNumber(n, locale)} {unit[key]}</option>)}
                  </select>
                </div>
              );
            })}
          </div>
          <fieldset className={group}>
            <legend className={heading}>{s.features}</legend>
            {flags.map(([key, label]) => option(key, label, filters[key], facets.flags[key], () => apply({ [key]: !filters[key] })))}
          </fieldset>
          {facets.suspension.length > 0 && (
            <fieldset className={group}>
              <legend className={heading}>{s.suspension}</legend>
              {facets.suspension.map(({ value, count }) => option(value, t.specs.suspensions[value], filters.suspension.includes(value), count, () => apply({ suspension: toggle(filters.suspension, value) })))}
            </fieldset>
          )}
          {facets.brakes.length > 0 && (
            <fieldset className={group}>
              <legend className={heading}>{s.brakes}</legend>
              {facets.brakes.map(({ value, count }) => option(value, t.specs.brakeKinds[value], filters.brakes.includes(value), count, () => apply({ brakes: toggle(filters.brakes, value) })))}
            </fieldset>
          )}
        </>
      )}
      <fieldset className={`${group} border-b-0`}>
        <legend className={heading}>{s.availability}</legend>
        {option("inStock", s.inStock, filters.inStock, facets.flags.inStock, () => apply({ inStock: !filters.inStock }))}
        {option("onSale", s.onSale, filters.onSale, facets.flags.onSale, () => apply({ onSale: !filters.onSale }))}
      </fieldset>
    </div>
  );

  return (
    <div className="lg:grid lg:grid-cols-[16rem_minmax(0,1fr)] lg:gap-12">
      <aside aria-label={s.filters} className="max-lg:hidden"><div className="border-t border-line">{panel("side")}</div></aside>
      <div>
        <div className="flex flex-wrap items-center gap-3 border-t border-line py-4">
          <p role="status" className="mr-auto text-[0.9375rem] text-mist max-sm:w-full">{plural(s.results, total, locale)}</p>
          <button type="button" className="btn btn-ghost px-4 max-sm:flex-1 lg:hidden" onClick={() => sheet.current?.showModal()}>
            <SlidersHorizontal className="size-4" aria-hidden />{s.filters}{chips.length > 0 && ` (${chips.length})`}
          </button>
          <label className="flex items-center gap-2 max-sm:flex-1">
            <span className="text-sm text-fog max-sm:sr-only">{s.sort}</span>
            <select className="field sm:w-auto sm:max-w-44" value={filters.sort} onChange={(event) => apply({ sort: event.target.value as Sort })}>
              {sorts.map((sort) => <option key={sort} value={sort}>{s.sorts[sort]}</option>)}
            </select>
          </label>
        </div>
        {chips.length > 0 && (
          <ul className="mb-6 flex flex-wrap gap-2">
            {chips.map((chip) => (
              <li key={chip.label}>
                <button type="button" onClick={() => apply(chip.clear)} aria-label={s.remove.replace("{name}", chip.label)} className="inline-flex min-h-9 items-center gap-1.5 rounded-full border border-line-strong pr-2.5 pl-3.5 text-sm hover:border-white">
                  {chip.label}<X className="size-3.5" aria-hidden />
                </button>
              </li>
            ))}
            <li><button type="button" onClick={clearAll} className="link min-h-9 px-2 text-sm text-mist">{s.clear}</button></li>
          </ul>
        )}
        <div aria-busy={pending} className={`transition-opacity duration-200 ${pending ? "opacity-50" : ""}`}>{children}</div>
      </div>
      <dialog ref={sheet} aria-label={s.filters} onClick={(event) => event.target === event.currentTarget && sheet.current?.close()}
        className="mt-auto mb-0 h-[88dvh] max-h-none w-full max-w-none rounded-t-lg border-t border-line-strong bg-coal open:animate-rise lg:hidden">
        <div className="flex h-full flex-col">
          <div className="flex items-center justify-between border-b border-line py-2 pr-2 pl-5">
            <h2 className="text-3xl">{s.filters}</h2>
            <button type="button" aria-label={t.nav.close} onClick={() => sheet.current?.close()} className="grid size-11 place-items-center rounded-md hover:bg-white/8"><X className="size-5" aria-hidden /></button>
          </div>
          <div className="flex-1 overflow-y-auto px-5">{panel("sheet")}</div>
          <div className="flex gap-3 border-t border-line p-4">
            <button type="button" className="btn btn-ghost flex-1" onClick={clearAll} disabled={!chips.length}>{s.clear}</button>
            <button type="button" className="btn btn-primary flex-1" onClick={() => sheet.current?.close()}>{plural(s.showResults, total, locale)}</button>
          </div>
        </div>
      </dialog>
    </div>
  );
}
