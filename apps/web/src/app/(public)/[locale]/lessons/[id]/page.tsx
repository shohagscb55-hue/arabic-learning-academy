import { ArrowLeft, ArrowRight, Clock } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { AudioButton } from "@/components/audio-button";
import { LessonMarkdown } from "@/components/lesson-markdown";
import { Breadcrumbs, breadcrumbLd, JsonLd, LanguageNotice, meaning, PhraseCard, Pill, WordRow } from "@/components/public/content";
import { ArabicText } from "@/components/text";
import { buttonVariants } from "@/components/ui/button";
import { hasLocale, type Locale } from "@/i18n/config";
import { getDictionary } from "@/i18n/get-dictionary";
import { publicGet, type S } from "@/lib/public-api";
import { absolute, alternates, fill, openGraph } from "@/lib/site";

export const revalidate = 300;

export function generateStaticParams() {
  return [];
}

const getLesson = cache((id: string, locale: Locale) =>
  /^\d+$/.test(id) ? publicGet<S["PublicLesson"]>(`lessons/${id}/`, locale) : Promise.resolve(null));

/** First prose paragraph of the Markdown, as a plain-text description. */
function summary(markdown: string) {
  const para = markdown.split(/\n\s*\n/).map((p) => p.trim()).find((p) => p && !p.startsWith("#") && !p.startsWith("|"));
  const text = (para ?? "").replace(/[*_`>#[\]]|\(https?:[^)]*\)/g, "").replace(/\s+/g, " ").trim();
  return text.length > 160 ? `${text.slice(0, 157)}…` : text;
}

export async function generateMetadata({ params }: PageProps<"/[locale]/lessons/[id]">): Promise<Metadata> {
  const { locale, id } = await params;
  if (!hasLocale(locale)) return {};
  const [t, lesson] = await Promise.all([getDictionary(locale), getLesson(id, locale)]);
  if (!lesson) return {};
  const path = `/lessons/${lesson.id}`;
  const description = summary(lesson.explanation) || t.site.description;
  return {
    title: `${lesson.title} — ${lesson.course.title}`,
    description,
    alternates: alternates(locale, path, lesson.available_languages.filter(hasLocale)),
    openGraph: openGraph(locale, path, lesson.title, description, t.site.name, "article"),
  };
}

export default async function LessonPage({ params }: PageProps<"/[locale]/lessons/[id]">) {
  const { locale, id } = await params;
  if (!hasLocale(locale)) notFound();
  const [t, lesson] = await Promise.all([getDictionary(locale), getLesson(id, locale)]);
  if (!lesson) notFound();
  const courseHref = `/${locale}/courses/${lesson.course.slug}`;
  const url = absolute(`/${locale}/lessons/${lesson.id}`);
  const Prev = locale === "ar" ? ArrowRight : ArrowLeft;
  const Next = locale === "ar" ? ArrowLeft : ArrowRight;

  return (
    <article className="mx-auto max-w-3xl">
      <Breadcrumbs items={[
        { href: `/${locale}/courses`, label: t.courses.title },
        { href: courseHref, label: lesson.course.title },
        { label: lesson.title },
      ]} />
      <header className="mb-6 space-y-3">
        <p className="text-sm text-muted-foreground">
          {[...new Set([lesson.course.unit_title, lesson.course.chapter_title])].join(" · ")}
        </p>
        <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">{lesson.title}</h1>
        {lesson.title_ar && <ArabicText as="p" size="lg" className="text-primary">{lesson.title_ar}</ArabicText>}
        <div className="flex flex-wrap gap-2">
          <Pill>{t.skills[lesson.skill] ?? lesson.skill}</Pill>
          <Pill><Clock className="me-1 size-3.5" aria-hidden />{lesson.estimated_minutes} {t.courses.minutes}</Pill>
        </div>
      </header>

      <LanguageNotice show={lesson.explanation_language !== locale} text={t.lesson.onlyInBengali} />
      <section lang={lesson.explanation_language} className="mb-10">
        <LessonMarkdown>{lesson.explanation}</LessonMarkdown>
      </section>

      {lesson.vocabulary.length > 0 && (
        <section aria-labelledby="vocab" className="mb-10">
          <h2 id="vocab" className="mb-2 text-2xl font-bold">{t.lesson.vocabulary}</h2>
          <ul className="divide-y rounded-xl border bg-card px-4">
            {lesson.vocabulary.map((w) => <WordRow key={w.id} w={w} locale={locale} t={t} />)}
          </ul>
        </section>
      )}

      {lesson.expressions.length > 0 && (
        <section aria-labelledby="phrases" className="mb-10">
          <h2 id="phrases" className="mb-4 text-2xl font-bold">{t.lesson.expressions}</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {lesson.expressions.map((e) => <PhraseCard key={e.id} e={e} locale={locale} t={t} />)}
          </div>
        </section>
      )}

      {lesson.dialogues.map((d) => (
        <section key={d.id} aria-label={d.title_bn} className="mb-10">
          <h2 className="mb-1 text-2xl font-bold">{t.lesson.dialogues}</h2>
          <p lang="bn" className="mb-4 text-muted-foreground">{d.title_bn}</p>
          <ol className="space-y-3">
            {d.lines.map((line) => (
              <li key={line.id} className="rounded-xl border bg-card p-4">
                <div className="flex items-start justify-between gap-3">
                  <span lang="bn" className="text-sm font-semibold text-muted-foreground">{line.speaker_bn}</span>
                  <AudioButton text={line.arabic} label={t.lesson.listen} size="icon-sm" />
                </div>
                <ArabicText size="md">{line.arabic}</ArabicText>
                <p lang="bn" className="bengali text-sm text-muted-foreground">{line.pronunciation_bn}</p>
                <p>{meaning(locale, line.meaning_bn, line.meaning_en)}</p>
              </li>
            ))}
          </ol>
        </section>
      ))}

      <aside className="mb-10 rounded-2xl border bg-muted/40 p-6">
        <h2 className="mb-2 text-xl font-bold">{t.lesson.practiceTitle}</h2>
        <p className="mb-4 text-muted-foreground">
          {lesson.exercise_count > 0 ? fill(t.lesson.practiceBody, { count: lesson.exercise_count }) : t.lesson.practiceNone}
        </p>
        <div className="flex flex-wrap gap-3">
          <Link href={lesson.exercise_count > 0 ? `/lessons/${lesson.id}/practice` : `/lessons/${lesson.id}`} className={buttonVariants()}>
            {t.lesson.practiceTitle}
          </Link>
          <Link href="/register" className={buttonVariants({ variant: "outline" })}>{t.nav.register}</Link>
        </div>
      </aside>

      <nav className="flex items-center justify-between gap-3 border-t pt-6" aria-label={t.lesson.backToCourse}>
        {lesson.neighbours.previous ? (
          <Link href={`/${locale}/lessons/${lesson.neighbours.previous}`} rel="prev" className={buttonVariants({ variant: "ghost" })}>
            <Prev className="size-4" aria-hidden /> {t.lesson.previous}
          </Link>
        ) : <span />}
        <Link href={courseHref} className={buttonVariants({ variant: "link" })}>{t.lesson.backToCourse}</Link>
        {lesson.neighbours.next ? (
          <Link href={`/${locale}/lessons/${lesson.neighbours.next}`} rel="next" className={buttonVariants({ variant: "ghost" })}>
            {t.lesson.next} <Next className="size-4" aria-hidden />
          </Link>
        ) : <span />}
      </nav>

      <JsonLd data={{
        "@context": "https://schema.org",
        "@type": "LearningResource",
        name: lesson.title,
        alternateName: lesson.title_ar || undefined,
        url,
        inLanguage: lesson.explanation_language,
        learningResourceType: "Lesson",
        teaches: t.skills[lesson.skill] ?? lesson.skill,
        timeRequired: `PT${lesson.estimated_minutes}M`,
        isAccessibleForFree: true,
        datePublished: lesson.published_at ?? undefined,
        dateModified: lesson.updated_at,
        isPartOf: { "@type": "Course", name: lesson.course.title, url: absolute(courseHref) },
      }} />
      <JsonLd data={breadcrumbLd([
        { name: t.courses.title, url: absolute(`/${locale}/courses`) },
        { name: lesson.course.title, url: absolute(courseHref) },
        { name: lesson.title, url },
      ])} />
    </article>
  );
}
