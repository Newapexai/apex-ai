"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { quoteCart } from "@/lib/actions/cart";
import type { CartItem, Quote } from "@/lib/cart-types";

type Request = { items: CartItem[]; delivery: "courier" | "pickup" | null; region: string; code: string };

/** Keeps the server's prices, stock and totals in step with the cart. The last answer stays visible while a new one loads. */
export function useQuote({ items, delivery, region, code }: Request) {
  const [quote, setQuote] = useState<Quote | null>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "failed">("loading");
  const [attempt, setAttempt] = useState(0);
  const latest = useRef(0);
  const key = JSON.stringify([items, delivery, region, code]);

  useEffect(() => {
    const [list, method, place, discount] = JSON.parse(key) as [CartItem[], Request["delivery"], string, string];
    const id = ++latest.current;
    if (!list.length) return;
    const timer = setTimeout(() => {
      setStatus("loading");
      quoteCart({ items: list, delivery: method, region: method === "courier" && place ? place : null, code: discount || null }).then(
        (result) => {
          if (id !== latest.current) return;
          if (result) setQuote(result);
          setStatus(result ? "ready" : "failed");
        },
        () => id === latest.current && setStatus("failed"),
      );
    }, 120);
    return () => clearTimeout(timer);
  }, [key, attempt]);

  return { quote: items.length ? quote : null, status, replace: setQuote, retry: useCallback(() => setAttempt((n) => n + 1), []) };
}
