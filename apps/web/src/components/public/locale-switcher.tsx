"use client";

import { Languages } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { LOCALE_COOKIE, localeNames, type Locale } from "@/i18n/config";

const SHORT: Record<Locale, string> = { bn: "বাং", en: "EN", ar: "ع" };

/** Same page in another language; remembers the choice for visits to "/". */
export function LocaleSwitcher({ current, locales, label }: { current: Locale; locales: readonly Locale[]; label: string }) {
  const pathname = usePathname() ?? `/${current}`;
  const rest = pathname.split("/").slice(2).join("/");
  return (
    <nav aria-label={label} className="flex items-center gap-1 text-sm">
      <Languages className="hidden size-4 text-muted-foreground sm:block" aria-hidden />
      {locales.map((l) => (
        <Link
          key={l}
          href={`/${l}${rest ? `/${rest}` : ""}`}
          hrefLang={l}
          lang={l}
          aria-current={l === current ? "true" : undefined}
          onClick={() => { document.cookie = `${LOCALE_COOKIE}=${l}; path=/; max-age=31536000; samesite=lax`; }}
          className={l === current ? "rounded px-1.5 py-0.5 font-semibold text-primary" : "rounded px-1.5 py-0.5 hover:bg-muted"}
        >
          <span className="sm:hidden" aria-hidden>{SHORT[l]}</span>
          <span className="sr-only sm:not-sr-only">{localeNames[l]}</span>
        </Link>
      ))}
    </nav>
  );
}
