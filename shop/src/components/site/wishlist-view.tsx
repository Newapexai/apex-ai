"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Empty } from "@/components/ui/page-head";
import { useI18n } from "@/i18n/client";
import { wishlistCards } from "@/lib/actions/lists";
import { useMounted, useWishlist } from "@/lib/client/store";
import { isSignedIn } from "./wishlist-sync";

export function WishlistView() {
  const { t, locale } = useI18n();
  const mounted = useMounted();
  const ids = useWishlist();
  const [cards, setCards] = useState<Awaited<ReturnType<typeof wishlistCards>> | null>(null);
  const [failed, setFailed] = useState(0);
  const missing = ids.some((id) => !cards?.some((c) => c.id === id));
  const wanted = missing ? ids.join(",") : "";

  // Taking a product off the list needs no request; only new ones are loaded.
  useEffect(() => {
    if (!wanted) return;
    let current = true;
    wishlistCards(wanted.split(","), locale).then((result) => current && setCards(result), () => current && setFailed((n) => n + 1));
    return () => { current = false; };
  }, [wanted, locale]);

  if (!mounted || (ids.length > 0 && !cards && !failed)) return <div aria-hidden className="h-96 border-t border-line" />;
  const shown = ids.flatMap((id) => cards?.find((c) => c.id === id) ?? []);
  if (!shown.length) return failed && ids.length ? <Empty title={t.common.error} text={t.common.errorText} /> : <Empty title={t.wishlist.empty} text={t.wishlist.emptyText}><Link href={`/${locale}/shop`} className="btn btn-primary">{t.common.toShop}</Link></Empty>;
  return (
    <>
      <ul className="grid grid-cols-2 gap-x-4 gap-y-10 border-t border-line pt-8 md:grid-cols-3 lg:grid-cols-4 lg:gap-x-6">{shown.map((c) => <li key={c.id}>{c.card}</li>)}</ul>
      {!isSignedIn() && <p className="mt-10 text-mist">{t.wishlist.local} <Link href={`/${locale}/login?next=/wishlist`} className="link text-white">{t.auth.login}</Link></p>}
    </>
  );
}
