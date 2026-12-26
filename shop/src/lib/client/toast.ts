"use client";

import { useSyncExternalStore } from "react";

export type Toast = { id: number; text: string; href?: string; action?: string; tone?: "ok" | "error" };

let current: Toast | null = null;
let timer: ReturnType<typeof setTimeout> | undefined;
const listeners = new Set<() => void>();
const emit = () => listeners.forEach((listener) => listener());

export function toast(message: Omit<Toast, "id">) {
  current = { ...message, id: (current?.id ?? 0) + 1 };
  clearTimeout(timer);
  timer = setTimeout(dismissToast, 6000);
  emit();
}
export function dismissToast() {
  clearTimeout(timer);
  current = null;
  emit();
}
export const useToast = () =>
  useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => current,
    () => null,
  );
