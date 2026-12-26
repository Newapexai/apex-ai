import { ArrowUpRight } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { type Locale, pick } from "@/i18n/config";
import { type Category, isVehicle } from "@/lib/catalog/types";

export function CategoryTiles({ categories, locale }: { categories: Category[]; locale: Locale }) {
  return (
    <ul className="grid grid-cols-2 gap-3 lg:grid-cols-6 lg:gap-4">
      {categories.map((category) => {
        const vehicle = isVehicle(category.kind);
        return (
          <li key={category.id} className={vehicle ? "col-span-2" : "lg:col-span-3"}>
            <Link href={`/${locale}/shop/${category.slug}`} className={`group relative flex overflow-hidden rounded-lg bg-steel ${vehicle ? "aspect-[16/10] lg:aspect-[4/5] xl:aspect-square" : "aspect-square sm:aspect-[5/2]"}`}>
              {category.imageUrl && (
                <Image src={category.imageUrl} alt="" fill sizes={vehicle ? "(min-width: 1024px) 33vw, 100vw" : "50vw"}
                  className="object-cover transition-[scale] duration-700 ease-out group-hover:scale-105" />
              )}
              <span className="absolute inset-0 bg-linear-to-t from-black/85 via-black/25 to-transparent" />
              <span className="relative mt-auto flex w-full items-end justify-between gap-3 p-4 lg:p-6">
                <span className={`font-display font-bold leading-[0.95] ${vehicle ? "text-[clamp(1.9rem,3vw,2.9rem)]" : "text-[clamp(1.5rem,2.4vw,2.3rem)]"}`}>{pick(category.name, locale)}</span>
                <ArrowUpRight className="mb-1 size-6 shrink-0 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" aria-hidden />
              </span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
