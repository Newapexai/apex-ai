"use client";

import { useSyncExternalStore } from "react";
import type { CartItem } from "@/lib/cart-types";

/** Small localStorage-backed stores that stay in step between components and browser tabs. */
function createStore<T>(key: string, initial: T, isValid: (value: unknown) => value is T) {
  const listeners = new Set<() => void>();
  let value = initial;
  let raw: string | null | undefined;

  const read = (): T => {
    let stored: string | null = null;
    try {
      stored = localStorage.getItem(key);
    } catch {
      return value;
    }
    if (stored === raw) return value;
    raw = stored;
    try {
      const parsed: unknown = stored ? JSON.parse(stored) : initial;
      value = isValid(parsed) ? parsed : initial;
    } catch {
      value = initial;
    }
    return value;
  };
  const emit = () => listeners.forEach((listener) => listener());
  const onStorage = (event: StorageEvent) => {
    if (event.key === key || event.key === null) emit();
  };

  return {
    get: read,
    set(next: T) {
      value = next;
      try {
        raw = JSON.stringify(next);
        localStorage.setItem(key, raw);
      } catch {
        // Private mode or full storage: the value still works until the page is closed.
        raw = null;
      }
      emit();
    },
    subscribe(listener: () => void) {
      if (listeners.size === 0) window.addEventListener("storage", onStorage);
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
        if (listeners.size === 0) window.removeEventListener("storage", onStorage);
      };
    },
    initial: () => initial,
  };
}

const isStrings = (value: unknown): value is string[] => Array.isArray(value) && value.every((v) => typeof v === "string");
const isCart = (value: unknown): value is CartItem[] =>
  Array.isArray(value) && value.every((v) => typeof v?.variantId === "string" && Number.isInteger(v?.quantity) && v.quantity > 0);

const EMPTY: never[] = [];
const cartStore = createStore<CartItem[]>("shop.cart", EMPTY, isCart);
const wishlistStore = createStore<string[]>("shop.wishlist", EMPTY, isStrings);
const compareStore = createStore<string[]>("shop.compare", EMPTY, isStrings);
const codeStore = createStore<string>("shop.code", "", (v): v is string => typeof v === "string");
const regionStore = createStore<string>("shop.region", "", (v): v is string => typeof v === "string");

const use = <T,>(store: ReturnType<typeof createStore<T>>) => useSyncExternalStore(store.subscribe, store.get, store.initial);

export const useCart = () => use(cartStore);
export const useWishlist = () => use(wishlistStore);
export const useCompare = () => use(compareStore);
export const useDiscountCode = () => use(codeStore);
export const useRegion = () => use(regionStore);
/** False on the server and during hydration, true afterwards. */
export const useMounted = () => useSyncExternalStore(() => () => {}, () => true, () => false);

export const cart = {
  add(variantId: string, quantity = 1, stock = 99) {
    const items = cartStore.get();
    const existing = items.find((i) => i.variantId === variantId);
    const next = Math.min((existing?.quantity ?? 0) + quantity, stock, 99);
    cartStore.set(existing ? items.map((i) => (i === existing ? { variantId, quantity: next } : i)) : [...items, { variantId, quantity: next }]);
  },
  setQuantity: (variantId: string, quantity: number) =>
    cartStore.set(cartStore.get().map((i) => (i.variantId === variantId ? { variantId, quantity: Math.min(Math.max(quantity, 1), 99) } : i))),
  remove: (variantId: string) => cartStore.set(cartStore.get().filter((i) => i.variantId !== variantId)),
  clear: () => {
    cartStore.set([]);
    codeStore.set("");
  },
  setCode: (code: string) => codeStore.set(code),
  setRegion: (region: string) => regionStore.set(region),
};

export const wishlist = {
  get: wishlistStore.get,
  set: (ids: string[]) => wishlistStore.set(ids),
  toggle(productId: string): boolean {
    const ids = wishlistStore.get();
    const adding = !ids.includes(productId);
    wishlistStore.set(adding ? [productId, ...ids].slice(0, 200) : ids.filter((id) => id !== productId));
    return adding;
  },
};

export const MAX_COMPARE = 4;
export const compare = {
  /** Slugs, so the comparison has a readable link. Returns false when the list is full. */
  toggle(slug: string): boolean {
    const slugs = compareStore.get();
    if (slugs.includes(slug)) compareStore.set(slugs.filter((s) => s !== slug));
    else if (slugs.length >= MAX_COMPARE) return false;
    else compareStore.set([...slugs, slug]);
    return true;
  },
  set: (slugs: string[]) => compareStore.set(slugs.slice(0, MAX_COMPARE)),
  clear: () => compareStore.set([]),
};
