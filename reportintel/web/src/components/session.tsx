"use client";

import { createContext, useContext } from "react";
import type { Me } from "@/lib/types";

export const Session = createContext<{ me: Me; reload: () => void } | null>(null);

export function useMe() {
  const s = useContext(Session);
  if (!s) throw new Error("outside of the signed-in area");
  return { ...s, has: (feature: string) => s.me.subscription.status === "active" && s.me.subscription.features.includes(feature) };
}
