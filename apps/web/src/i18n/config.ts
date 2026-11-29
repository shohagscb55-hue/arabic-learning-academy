/** Locales of the public website. The student area stays Bengali-first (see docs/PRODUCTION_ARCHITECTURE.md). */
export const locales = ["bn", "en", "ar"] as const;
export type Locale = (typeof locales)[number];
export const defaultLocale: Locale = "bn";
export const LOCALE_COOKIE = "ala_locale";

export const hasLocale = (value: string): value is Locale => (locales as readonly string[]).includes(value);
export const dirOf = (locale: Locale) => (locale === "ar" ? "rtl" : "ltr");

/** Open Graph locale tags. */
export const ogLocale: Record<Locale, string> = { bn: "bn_BD", en: "en_US", ar: "ar_SA" };
export const localeNames: Record<Locale, string> = { bn: "বাংলা", en: "English", ar: "العربية" };

/** First supported language in an Accept-Language header, else Bengali. */
export function negotiateLocale(acceptLanguage: string | null | undefined): Locale {
  const tags = (acceptLanguage ?? "")
    .split(",")
    .map((part) => {
      const [tag, q] = part.trim().split(";q=");
      return { lang: tag.toLowerCase().slice(0, 2), q: q === undefined ? 1 : Number(q) || 0 };
    })
    .filter((t) => t.q > 0)
    .sort((a, b) => b.q - a.q);
  return tags.map((t) => t.lang).find(hasLocale) ?? defaultLocale;
}
