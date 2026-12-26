"use client";

import { GitCompareArrows, Heart } from "lucide-react";
import { isSignedIn } from "@/components/site/wishlist-sync";
import { useI18n } from "@/i18n/client";
import { saveWish } from "@/lib/actions/wishlist";
import { compare, useCompare, useWishlist, wishlist } from "@/lib/client/store";
import { toast } from "@/lib/client/toast";

const round = "grid size-10 @3xs:size-11 place-items-center rounded-full bg-white/85 text-ink transition-colors hover:bg-white focus-visible:outline-ink focus-visible:-outline-offset-4";
const ghost = "btn btn-ghost aria-pressed:border-white";

/** `name` gives every heart on a page its own label for screen readers. */
export function WishButton({ productId, name, variant = "round" }: { productId: string; name: string; variant?: "round" | "button" }) {
  const { t } = useI18n();
  const on = useWishlist().includes(productId);
  const label = on ? t.product.wishlistRemove : t.product.wishlistAdd;
  return (
    <button
      type="button"
      aria-pressed={on}
      aria-label={`${t.nav.wishlist}: ${name}`}
      title={label}
      className={variant === "round" ? round : ghost}
      onClick={() => {
        const added = wishlist.toggle(productId);
        if (isSignedIn()) void saveWish(productId, added).catch(() => toast({ text: t.common.error, tone: "error" }));
      }}
    >
      <Heart className={`size-5 transition-transform ${on ? "scale-110 fill-signal-solid text-signal-solid" : ""}`} aria-hidden />
      {variant === "button" && <span>{t.nav.wishlist}</span>}
    </button>
  );
}

export function CompareButton({ slug, name, variant = "round" }: { slug: string; name: string; variant?: "round" | "button" }) {
  const { t } = useI18n();
  const on = useCompare().includes(slug);
  const label = on ? t.product.compareRemove : t.product.compareAdd;
  return (
    <button
      type="button"
      aria-pressed={on}
      aria-label={`${t.nav.compare}: ${name}`}
      title={label}
      className={variant === "round" ? `${round} aria-pressed:bg-ink aria-pressed:text-white` : `${ghost} aria-pressed:bg-white/8`}
      onClick={() => {
        if (!compare.toggle(slug)) toast({ text: t.product.compareFull, tone: "error" });
      }}
    >
      <GitCompareArrows className="size-5" aria-hidden />
      {variant === "button" && <span>{t.nav.compare}</span>}
    </button>
  );
}
