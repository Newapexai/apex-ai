"use client";

import { createContext, use } from "react";
import type { Locale } from "./config";
import type { ClientDictionary } from "./sections";

type Value = { locale: Locale; t: ClientDictionary; eurRate: number; demoMode: boolean };

const Context = createContext<Value | null>(null);
export function I18nProvider({ children, ...value }: Value & { children: React.ReactNode }) {
  return <Context value={value}>{children}</Context>;
}
export function useI18n(): Value {
  const value = use(Context);
  if (!value) throw new Error("useI18n is used outside I18nProvider");
  return value;
}
