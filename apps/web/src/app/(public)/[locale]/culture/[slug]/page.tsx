import { ExternalLink, ShieldCheck } from "lucide-react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { cache } from "react";

import { LessonMarkdown } from "@/components/lesson-markdown";
import { Breadcrumbs, breadcrumbLd, JsonLd, LanguageNotice, PhraseCard, Pill } from "@/components/public/content";
import { ArabicText } from "@/components/text";
import { hasLocale, type Locale } from "@/i18n/config";
import { getDictionary } from "@/i18n/get-dictionary";
import { publicGet, type S } from "@/lib/public-api";
import { absolute, alternates, openGraph } from "@/lib/site";

export const revalidate = 300;

export function generateStaticParams() {
  return [];
}

const getTopic = cache((slug: string, locale: Locale) =>
  publicGet<S["PublicCultureTopicDetail"]>(`culture/topics/${encodeURIComponent(slug)}/`, locale));

function excerpt(markdown: string) {
  const text = markdown.replace(/[#*_`>|[\]]/g, " ").replace(/\s+/g, " ").trim();
  return text.length > 160 ? `${text.slice(0, 157)}…` : text;
}

export async function generateMetadata({ params }: PageProps<"/[locale]/culture/[slug]">): Promise<Metadata> {
  const { locale, slug } = await params;
  if (!hasLocale(locale)) return {};
  const [t, topic] = await Promise.all([getDictionary(locale), getTopic(slug, locale)]);
  if (!topic) return {};
  const path = `/culture/${topic.slug}`;
  return {
    title: topic.title,
    description: excerpt(topic.body),
    alternates: alternates(locale, path, topic.available_languages),
    openGraph: openGraph(locale, path, topic.title, excerpt(topic.body), t.site.name, "article"),
  };
}

export default async function CultureTopicPage({ params }: PageProps<"/[locale]/culture/[slug]">) {
  const { locale, slug } = await params;
  if (!hasLocale(locale)) notFound();
  const [t, topic] = await Promise.all([getDictionary(locale), getTopic(slug, locale)]);
  if (!topic) notFound();
  const url = absolute(`/${locale}/culture/${topic.slug}`);

  return (
    <article className="mx-auto max-w-3xl">
      <Breadcrumbs items={[{ href: `/${locale}`, label: t.nav.home }, { href: `/${locale}/culture`, label: t.culture.title }, { label: topic.title }]} />
      <header className="mb-6 space-y-3">
        <p className="text-sm text-muted-foreground">
          {topic.kind === "legal" ? t.culture.legal : t.culture.custom} · {t.culture.categories[topic.category] ?? topic.category}
        </p>
        <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">{topic.title}</h1>
        {topic.title_ar && <ArabicText as="p" size="md" className="text-primary">{topic.title_ar}</ArabicText>}
      </header>

      {topic.kind === "legal" && (
        <aside className="mb-6 space-y-2 rounded-xl border bg-muted/40 p-4 text-sm">
          <Pill><ShieldCheck className="me-1 size-3.5" aria-hidden />
            {topic.review_status === "verified" ? t.culture.verified : topic.review_status === "review_due" ? t.culture.reviewDue : t.culture.unverified}
          </Pill>
          {topic.source_url && (
            <p>
              {t.culture.source}:{" "}
              <a href={topic.source_url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 underline">
                {topic.source_name || topic.source_url} <ExternalLink className="size-3.5" aria-hidden />
              </a>
            </p>
          )}
          {topic.source_checked_on && <p>{t.culture.checkedOn}: <time dateTime={topic.source_checked_on}>{topic.source_checked_on}</time></p>}
          {topic.review_due_on && <p>{t.culture.nextCheck}: <time dateTime={topic.review_due_on}>{topic.review_due_on}</time></p>}
          <p className="text-muted-foreground">{t.culture.legalNote}</p>
        </aside>
      )}

      <LanguageNotice show={topic.body_language !== locale} text={t.culture.onlyInBengali} />
      <section lang={topic.body_language} className="mb-10">
        <LessonMarkdown>{topic.body}</LessonMarkdown>
      </section>

      {topic.key_phrases.length > 0 && (
        <section aria-labelledby="phrases" className="mb-10">
          <h2 id="phrases" className="mb-4 text-2xl font-bold">{t.culture.keyPhrases}</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {topic.key_phrases.map((e) => <PhraseCard key={e.id} e={e} locale={locale} t={t} />)}
          </div>
        </section>
      )}

      <JsonLd data={{
        "@context": "https://schema.org",
        "@type": "Article",
        headline: topic.title,
        url,
        inLanguage: topic.body_language,
        dateModified: topic.updated_at,
        publisher: { "@type": "Organization", name: t.site.name },
        ...(topic.source_url ? { citation: topic.source_url } : {}),
      }} />
      <JsonLd data={breadcrumbLd([
        { name: t.nav.home, url: absolute(`/${locale}`) },
        { name: t.culture.title, url: absolute(`/${locale}/culture`) },
        { name: topic.title, url },
      ])} />
    </article>
  );
}
