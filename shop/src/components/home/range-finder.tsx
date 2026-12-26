"use client";

import { ArrowRight } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useDeferredValue, useState } from "react";
import { Money } from "@/components/ui/price";
import { useI18n } from "@/i18n/client";
import { fill, plural } from "@/i18n/config";

/** `reach` is the planned real range, already 60% of the claim. Sorted by price. */
export type RangeVehicle = { slug: string; name: string; reach: number; price: number; image: string | null };
const MAX = 90;

export function RangeFinder({ vehicles }: { vehicles: RangeVehicle[] }) {
  const { t, locale, eurRate } = useI18n();
  const [km, setKm] = useState(20);
  const shownKm = useDeferredValue(km);
  const matches = vehicles.filter((v) => v.reach >= shownKm);
  const h = t.home;
  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-16">
      <div>
        <h2 id="range-title" className="text-[clamp(2.25rem,4.5vw,3.5rem)]">{h.rangeTitle}</h2>
        <p className="mt-4 max-w-prose text-mist">{h.rangeText}</p>
        <p className="num mt-8 text-[clamp(6rem,14vw,10rem)] leading-[0.8] font-extrabold" aria-hidden>
          {km}<span className="ml-2 text-[0.35em] font-semibold text-mist">{t.specs.units.km}</span>
        </p>
        <label className="mt-5 block">
          <span className="sr-only">{h.rangeLabel}</span>
          <input type="range" min={5} max={MAX} step={5} value={km} onChange={(event) => setKm(Number(event.target.value))} aria-valuetext={`${km} ${t.specs.units.km}`}
            className="range" style={{ "--fill": `${((km - 5) / (MAX - 5)) * 100}%` } as React.CSSProperties} />
        </label>
      </div>
      <div className="flex flex-col">
        <p aria-live="polite" className="border-b border-line pb-3 font-medium">{matches.length ? plural(h.rangeMatches, matches.length, locale) : h.rangeNone}</p>
        <ul>
          {matches.slice(0, 4).map((v) => (
            <li key={v.slug} className="animate-fade border-b border-line">
              <Link href={`/${locale}/product/${v.slug}`} className="group flex items-center gap-4 py-3 transition-colors hover:bg-white/3">
                <span className="studio relative h-20 w-24 shrink-0 overflow-hidden rounded-md">
                  {v.image && <Image src={v.image} alt="" fill sizes="96px" className="object-contain p-1.5 mix-blend-multiply transition-[scale] duration-300 group-hover:scale-105" />}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="font-display block text-[1.6rem] leading-none font-bold">{v.name}</span>
                  <span className="mt-1.5 block text-sm text-mist">{fill(h.rangeCovers, { km: v.reach })}</span>
                </span>
                <span className="num text-xl sm:text-2xl"><Money value={v.price} rate={eurRate} locale={locale} /></span>
              </Link>
            </li>
          ))}
        </ul>
        {matches.length > 0 && (
          <Link href={`/${locale}/shop?range=${Math.ceil(shownKm / 0.6)}`} className="group mt-4 inline-flex min-h-11 items-center gap-2 self-start text-[0.9375rem] font-medium text-mist hover:text-white">
            {h.rangeCta}<ArrowRight className="size-4 transition-transform group-hover:translate-x-1" aria-hidden />
          </Link>
        )}
      </div>
    </div>
  );
}
