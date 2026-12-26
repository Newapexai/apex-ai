"use client";

import { useEffect } from "react";
import { mergeWishlist } from "@/lib/actions/wishlist";
import { wishlist } from "@/lib/client/store";

export const isSignedIn = () => document.cookie.includes("signed-in=1");

/** Once per visit, joins the list on this device with the one in the account. */
export function WishlistSync() {
  useEffect(() => {
    if (!isSignedIn() || sessionStorage.getItem("shop.synced")) return;
    sessionStorage.setItem("shop.synced", "1");
    mergeWishlist(wishlist.get()).then((ids) => ids && wishlist.set(ids), () => sessionStorage.removeItem("shop.synced"));
  }, []);
  return null;
}
