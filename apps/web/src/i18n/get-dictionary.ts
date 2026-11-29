import "server-only";

import type { Locale } from "./config";
import bn from "./dictionaries/bn";

export type Dictionary = typeof bn;

const loaders: Record<Locale, () => Promise<Dictionary>> = {
  bn: async () => bn,
  en: () => import("./dictionaries/en").then((m) => m.default),
  ar: () => import("./dictionaries/ar").then((m) => m.default),
};

export const getDictionary = (locale: Locale) => loaders[locale]();
