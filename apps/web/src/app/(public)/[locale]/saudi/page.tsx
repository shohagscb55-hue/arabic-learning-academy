import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { Breadcrumbs, PageTitle, PhraseCard } from "@/components/public/content";
import { hasLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/get-dictionary";
import { publicGet, type S } from "@/lib/public-api";
import { alternates, openGraph } from "@/lib/site";

export const revalidate = 300;

export async function generateMetadata({ params }: PageProps<"/[locale]/saudi">): Promise<Metadata> {
  const { locale } = await params;
  if (!hasLocale(locale)) return {};
  const t = await getDictionary(locale);
  return {
    title: t.saudi.title,
    description: t.saudi.intro,
    alternates: alternates(locale, "/saudi"),
    openGraph: openGraph(locale, "/saudi", t.saudi.title, t.saudi.intro, t.site.name),
  };
}

export default async function SaudiPage({ params }: PageProps<"/[locale]/saudi">) {
  const { locale } = await params;
  if (!hasLocale(locale)) notFound();
  const t = await getDictionary(locale);
  const phrases = (await publicGet<S["ArabicExpression"][]>("saudi/expressions/", locale)) ?? [];
  const groups = new Map<string, S["ArabicExpression"][]>();
  // Regional forms are shown inside their main phrase.
  for (const e of phrases.filter((p) => p.variant_of === null)) groups.set(e.situation, [...(groups.get(e.situation) ?? []), e]);

  return (
    <>
      <Breadcrumbs items={[{ href: `/${locale}`, label: t.nav.home }, { label: t.saudi.title }]} />
      <PageTitle title={t.saudi.title} intro={t.saudi.intro} />
      <nav aria-label={t.saudi.title} className="mb-8 flex flex-wrap gap-2">
        {[...groups.keys()].map((s) => (
          <a key={s} href={`#${s}`} className="rounded-full border px-3 py-1 text-sm hover:border-primary">
            {t.saudi.situations[s] ?? s}
          </a>
        ))}
      </nav>
      <div className="space-y-12">
        {[...groups.entries()].map(([situation, items]) => (
          <section key={situation} id={situation} aria-labelledby={`h-${situation}`} className="scroll-mt-20 space-y-4">
            <h2 id={`h-${situation}`} className="text-2xl font-bold">{t.saudi.situations[situation] ?? situation}</h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {items.map((e) => <PhraseCard key={e.id} e={e} locale={locale} t={t} />)}
            </div>
          </section>
        ))}
      </div>
    </>
  );
}
