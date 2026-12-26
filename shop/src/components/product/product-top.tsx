"use client";

import { Check, ShoppingBag } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Quantity } from "@/components/cart/quantity";
import { Money } from "@/components/ui/price";
import { useI18n } from "@/i18n/client";
import { pick, plural } from "@/i18n/config";
import { cart, useCart } from "@/lib/client/store";
import { toast } from "@/lib/client/toast";
import type { Variant } from "@/lib/catalog/types";
import { Gallery, type GalleryItem } from "./gallery";

type Props = {
  name: string; variants: Variant[]; compareAt: number | null; gallery: GalleryItem[];
  /** Server-rendered parts of the buying column. */
  head: React.ReactNode; actions: React.ReactNode; facts: React.ReactNode;
};

/** Gallery and buying column share the chosen version: picking a colour shows its photo, price and stock. */
export function ProductTop({ name, variants, compareAt, gallery, head, actions, facts }: Props) {
  const { t, locale, eurRate } = useI18n();
  const p = t.product;
  const [variant, setVariant] = useState(() => variants.find((v) => v.stock > 0) ?? variants[0]);
  const [quantity, setQuantity] = useState(1);
  const [photo, setPhoto] = useState(() => Math.max(gallery.findIndex((g) => g.url === variant.imageUrl), 0));
  const inCart = useCart().find((item) => item.variantId === variant.id)?.quantity ?? 0;
  const left = Math.max(variant.stock - inCart, 0);
  const lowest = Math.min(...variants.map((v) => v.price));
  const before = compareAt !== null && variant.price === lowest ? compareAt : null;
  const state = variant.stock === 0 ? "out" : variant.stock <= variant.low ? "low" : "in";

  const choose = (next: Variant) => {
    setVariant(next);
    setQuantity(1);
    const index = gallery.findIndex((g) => g.url === next.imageUrl);
    if (index >= 0) setPhoto(index);
  };

  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:gap-14">
      <div className="min-w-0"><Gallery items={gallery} active={photo} onChange={setPhoto} name={name} /></div>
      <div className="lg:pt-2">
        {head}
        <p className="num mt-7 flex flex-wrap items-baseline gap-x-4 gap-y-1 text-[2.75rem] font-extrabold">
          {before !== null && <span className="sr-only">{p.now}</span>}
          <Money value={variant.price} rate={eurRate} locale={locale} />
          {before !== null && <><span className="sr-only">{p.was}</span><s className="text-2xl font-medium text-fog decoration-signal"><Money value={before} rate={eurRate} locale={locale} /></s></>}
        </p>

        {variants.length > 1 && (
          <fieldset className="mt-6">
            <legend className="label">{p.version}</legend>
            <div className="flex flex-wrap gap-2">
              {variants.map((v) => (
                <label key={v.id} className={`relative inline-flex min-h-11 items-center gap-2 rounded-md border px-4 text-[0.9375rem] transition-colors has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-white ${v.id === variant.id ? "border-white bg-white/8" : "border-line-strong hover:border-fog"} ${v.stock === 0 ? "text-fog" : ""}`}>
                  <input type="radio" name="variant" value={v.id} checked={v.id === variant.id} onChange={() => choose(v)} className="sr-only" />
                  {pick(v.title, locale) || v.sku}
                  {v.stock === 0 && <span className="text-xs">({p.outOfStock.toLowerCase()})</span>}
                </label>
              ))}
            </div>
          </fieldset>
        )}

        <p className={`mt-6 flex items-center gap-2 text-[0.9375rem] ${state === "out" ? "text-fog" : ""}`} aria-live="polite">
          <span aria-hidden className={`size-2 rounded-full ${{ out: "border border-fog", low: "bg-warn", in: "bg-ok" }[state]}`} />
          {state === "out" ? p.outOfStock : state === "low" ? plural(p.lowStock, variant.stock, locale) : p.inStock}
        </p>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          {variant.stock > 1 && <Quantity value={Math.min(quantity, Math.max(left, 1))} max={Math.max(left, 1)} onChange={setQuantity} />}
          <button type="button" disabled={left === 0} className="btn btn-primary min-h-13 flex-1 px-8 text-base"
            onClick={() => {
              cart.add(variant.id, Math.min(quantity, left), variant.stock);
              setQuantity(1);
              toast({ text: p.added, href: `/${locale}/cart`, action: p.viewCart });
            }}>
            <ShoppingBag className="size-5" aria-hidden />{variant.stock === 0 ? p.outOfStock : p.addToCart}
          </button>
        </div>
        {inCart > 0 && <p className="mt-3 flex items-center gap-2 text-sm text-mist"><Check className="size-4" aria-hidden />{p.added} ({inCart}). <Link href={`/${locale}/cart`} className="link">{p.viewCart}</Link></p>}
        {actions}
        {facts}
      </div>
    </div>
  );
}
