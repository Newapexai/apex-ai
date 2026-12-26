import type { Locale } from "./config";
import { en } from "./en";
import { ro, type Dictionary } from "./ro";
import { ru } from "./ru";

const dictionaries: Record<Locale, Dictionary> = { ro, ru, en };
export const getDictionary = (locale: Locale): Dictionary => dictionaries[locale];
export type { Dictionary };
