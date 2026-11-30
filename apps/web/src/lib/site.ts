import "server-only";

import type { Metadata } from "next";

import { defaultLocale, locales, ogLocale, type Locale } from "@/i18n/config";

/** Public origin of the website, read at request time (not frozen at build). */
export function siteUrl(): string {
  return (process.env.SITE_URL || "http://localhost:3000").replace(/\/$/, "");
}

export const absolute = (path: string) => `${siteUrl()}${path}`;

/**
 * canonical + hreflang for a page that exists at `/{locale}{path}`.
 * `available` lists the locales whose *content* is really in that language. A locale that would only show a
 * Bengali fallback is not advertised, and its canonical points at the Bengali page (no duplicate content).
 */
export function alternates(locale: Locale, path: string, available: readonly Locale[] = locales): Metadata["alternates"] {
  const canonicalLocale = available.includes(locale) ? locale : defaultLocale;
  const languages: Record<string, string> = {};
  for (const l of available) languages[l] = absolute(`/${l}${path}`);
  languages["x-default"] = absolute(`/${defaultLocale}${path}`);
  return { canonical: absolute(`/${canonicalLocale}${path}`), languages };
}

export function openGraph(locale: Locale, path: string, title: string, description: string, siteName: string,
                          type: "website" | "article" = "website"): Metadata["openGraph"] {
  return {
    type, title, description, siteName,
    url: absolute(`/${locale}${path}`),
    locale: ogLocale[locale],
    alternateLocale: locales.filter((l) => l !== locale).map((l) => ogLocale[l]),
    images: [{ url: "/og-logo.png", width: 1200, height: 630, alt: siteName }],
  };
}

/** Replaces {name} placeholders in dictionary strings. */
export const fill = (template: string, values: Record<string, string | number>) =>
  template.replace(/\{(\w+)\}/g, (_, k: string) => String(values[k] ?? ""));
