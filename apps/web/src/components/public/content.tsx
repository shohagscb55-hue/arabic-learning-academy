import { ChevronRight } from "lucide-react";
import Link from "next/link";

import { AudioButton } from "@/components/audio-button";
import { ArabicText } from "@/components/text";
import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/get-dictionary";
import type { S } from "@/lib/public-api";
import { cn } from "@/lib/utils";

/** A backslash, built from its character code so no editor or tool can turn the escape into a raw "<". */
const BACKSLASH = String.fromCharCode(92);
const LS = String.fromCharCode(0x2028);
const PS = String.fromCharCode(0x2029);

/**
 * JSON for an inline <script>: every "<" becomes the JSON escape backslash-u003c (decoded back to "<" by JSON
 * parsers), so text written by content editors can never close the script tag. Line/paragraph separators are
 * escaped the same way for old parsers.
 */
export function jsonForScript(data: unknown) {
  return JSON.stringify(data)
    .split("<").join(`${BACKSLASH}u003c`)
    .split(LS).join(`${BACKSLASH}u2028`)
    .split(PS).join(`${BACKSLASH}u2029`);
}

/** Structured data for search engines (escaped with jsonForScript). */
export function JsonLd({ data }: { data: Record<string, unknown> }) {
  return <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonForScript(data) }} />;
}

export function Breadcrumbs({ items }: { items: { href?: string; label: string }[] }) {
  return (
    <nav aria-label="breadcrumb" className="mb-4 text-sm text-muted-foreground">
      <ol className="flex flex-wrap items-center gap-1">
        {items.map((item, i) => (
          <li key={i} className="flex items-center gap-1">
            {i > 0 && <ChevronRight className="size-3.5 rtl:rotate-180" aria-hidden />}
            {item.href ? <Link href={item.href} className="hover:underline">{item.label}</Link> : <span aria-current="page">{item.label}</span>}
          </li>
        ))}
      </ol>
    </nav>
  );
}

export function breadcrumbLd(items: { url: string; name: string }[]) {
  return {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: items.map((it, i) => ({ "@type": "ListItem", position: i + 1, name: it.name, item: it.url })),
  };
}

export function PageTitle({ title, intro }: { title: string; intro?: string }) {
  return (
    <header className="mb-8 space-y-2">
      <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">{title}</h1>
      {intro && <p className="max-w-3xl text-lg text-muted-foreground">{intro}</p>}
    </header>
  );
}

/** Content that only exists in Bengali is marked as such for readers of the English/Arabic site. */
export function LanguageNotice({ show, text }: { show: boolean; text: string }) {
  if (!show) return null;
  return <p className="mb-4 rounded-md border border-dashed bg-muted/50 px-3 py-2 text-sm text-muted-foreground">{text}</p>;
}

/** Meaning shown to a reader of `locale`: English where available on the English site, otherwise Bengali. */
export function meaning(locale: Locale, bn: string, en?: string | null) {
  return locale === "en" && en ? en : bn;
}

export function PhraseCard({ e, locale, t }: { e: S["ArabicExpression"]; locale: Locale; t: Dictionary }) {
  return (
    <article className="flex flex-col gap-2 rounded-xl border bg-card p-4">
      <div className="flex items-start justify-between gap-3">
        <AudioButton text={e.arabic} audio={e.audio} label={t.lesson.listen} />
        <ArabicText size="md" className="text-end">{e.arabic}</ArabicText>
      </div>
      {e.region !== "general" && <Pill className="w-fit">📍 {t.saudi.regions[e.region] ?? e.region_label}</Pill>}
      <p lang="bn" dir="ltr" className="bengali text-sm text-muted-foreground">{e.pronunciation_bn}</p>
      <p lang={locale === "en" && e.meaning_en ? "en" : "bn"} className="font-medium">{meaning(locale, e.meaning_bn, e.meaning_en)}</p>
      {locale === "ar" && e.meaning_en && <p lang="en" dir="ltr" className="text-sm text-muted-foreground">{e.meaning_en}</p>}
      {(e.fusha_equivalent || e.saudi_equivalent) && (
        <dl className="grid grid-cols-[auto_1fr] items-baseline gap-x-3 gap-y-1 text-sm">
          {e.fusha_equivalent && (<><dt className="text-muted-foreground">{t.saudi.fusha}</dt><dd><ArabicText as="span" size="sm">{e.fusha_equivalent}</ArabicText></dd></>)}
          {e.saudi_equivalent && (<><dt className="text-muted-foreground">{t.saudi.saudiForm}</dt><dd><ArabicText as="span" size="sm">{e.saudi_equivalent}</ArabicText></dd></>)}
        </dl>
      )}
      {e.variants.length > 0 && (
        <div className="rounded-lg border border-dashed p-2 text-sm">
          <p className="mb-1 text-xs text-muted-foreground">{t.saudi.regionalForms}</p>
          <ul className="space-y-1">
            {e.variants.map((v) => (
              <li key={v.id} className="flex items-center justify-between gap-2">
                <span>{t.saudi.regions[v.region] ?? v.region_label} <span lang="bn" className="text-muted-foreground">· {v.pronunciation_bn}</span></span>
                <span className="flex items-center gap-1">
                  <ArabicText as="span" size="sm">{v.arabic}</ArabicText>
                  <AudioButton text={v.arabic} audio={v.audio} size="icon-sm" label={t.lesson.listen} />
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {e.example_arabic && (
        <div className="mt-1 border-t pt-2 text-sm">
          <span className="text-muted-foreground">{t.saudi.example}</span>
          <div className="flex items-center justify-between gap-2">
            <AudioButton text={e.example_arabic} audio={e.audio} purpose="example" size="icon-sm" label={t.lesson.listen} />
            <ArabicText size="sm" className="text-end">{e.example_arabic}</ArabicText>
          </div>
          {e.example_bn && <p lang="bn" className="bengali text-muted-foreground">{e.example_bn}</p>}
        </div>
      )}
    </article>
  );
}

export function WordRow({ w, locale, t }: { w: S["Vocabulary"]; locale: Locale; t: Dictionary }) {
  return (
    <li className="flex items-center gap-3 py-3">
      <AudioButton text={w.arabic} audio={w.audio} label={t.lesson.listen} size="icon-sm" />
      <div className="min-w-0 flex-1">
        <p className="font-medium">{meaning(locale, w.meaning_bn, w.meaning_en)}</p>
        <p lang="bn" className="bengali text-sm text-muted-foreground">{w.pronunciation_bn}</p>
      </div>
      <ArabicText size="md" className="text-end">{w.arabic}</ArabicText>
    </li>
  );
}

export function Pill({ children, className }: { children: React.ReactNode; className?: string }) {
  return <span className={cn("inline-flex items-center rounded-full bg-muted px-2.5 py-0.5 text-xs font-medium", className)}>{children}</span>;
}
