import { ArrowRight, BookOpen, Headphones, Languages, ListChecks } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { CourseCard } from "@/components/public/course-card";
import { JsonLd, PhraseCard } from "@/components/public/content";
import { buttonVariants } from "@/components/ui/button";
import { hasLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/get-dictionary";
import { publicGet, type S } from "@/lib/public-api";
import { absolute, alternates, openGraph } from "@/lib/site";
import { cn } from "@/lib/utils";

export const revalidate = 300;

export async function generateMetadata({ params }: PageProps<"/[locale]">): Promise<Metadata> {
  const { locale } = await params;
  if (!hasLocale(locale)) return {};
  const t = await getDictionary(locale);
  return {
    alternates: alternates(locale, ""),
    openGraph: openGraph(locale, "", `${t.site.name} — ${t.site.tagline}`, t.site.description, t.site.name),
  };
}

const ICONS = [Languages, BookOpen, Headphones, ListChecks];

export default async function HomePage({ params }: PageProps<"/[locale]">) {
  const { locale } = await params;
  if (!hasLocale(locale)) notFound();
  const t = await getDictionary(locale);
  const [courses, phrases, topics] = await Promise.all([
    publicGet<S["PublicCourse"][]>("courses/", locale),
    publicGet<S["ArabicExpression"][]>("saudi/expressions/?situation=greetings", locale),
    publicGet<S["PublicCultureTopic"][]>("culture/topics/", locale),
  ]);

  return (
    <div className="space-y-16">
      <JsonLd data={{
        "@context": "https://schema.org",
        "@type": "WebSite",
        name: t.site.name,
        description: t.site.description,
        url: absolute(`/${locale}`),
        inLanguage: locale,
      }} />

      <section className="grid items-center gap-8 py-6 md:grid-cols-[1.4fr_1fr]">
        <div className="space-y-5">
          <h1 className="text-4xl font-bold leading-tight tracking-tight sm:text-5xl">{t.home.heroTitle}</h1>
          <p className="max-w-2xl text-lg text-muted-foreground">{t.home.heroBody}</p>
          <div className="flex flex-wrap gap-3">
            <Link href="/register" className={buttonVariants({ size: "lg" })}>{t.home.ctaStart}</Link>
            <Link href={`/${locale}/courses`} className={buttonVariants({ size: "lg", variant: "outline" })}>{t.home.ctaCourses}</Link>
          </div>
        </div>
        <div aria-hidden className="rounded-2xl border bg-card p-6 text-center shadow-sm">
          <p className="arabic text-5xl leading-relaxed text-primary">أَهْلًا وَسَهْلًا</p>
          <p lang="bn" className="bengali mt-2 text-muted-foreground">আহলান ওয়া সাহলান</p>
        </div>
      </section>

      <section aria-labelledby="features" className="space-y-6">
        <h2 id="features" className="text-2xl font-bold">{t.home.featuresTitle}</h2>
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {t.home.features.map((f, i) => {
            const Icon = ICONS[i % ICONS.length];
            return (
              <li key={f.title} className="rounded-xl border bg-card p-5">
                <Icon className="mb-3 size-6 text-primary" aria-hidden />
                <h3 className="mb-1 font-semibold">{f.title}</h3>
                <p className="text-sm text-muted-foreground">{f.body}</p>
              </li>
            );
          })}
        </ul>
      </section>

      {courses && courses.length > 0 && (
        <section aria-labelledby="courses" className="space-y-6">
          <SectionHead id="courses" title={t.home.coursesTitle} href={`/${locale}/courses`} more={t.home.seeAll} />
          <div className="grid gap-4 sm:grid-cols-2">
            {courses.map((c) => <CourseCard key={c.slug} course={c} locale={locale} t={t} />)}
          </div>
        </section>
      )}

      {phrases && phrases.length > 0 && (
        <section aria-labelledby="saudi" className="space-y-6">
          <SectionHead id="saudi" title={t.home.saudiTitle} body={t.home.saudiBody} href={`/${locale}/saudi`} more={t.home.seeAll} />
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {phrases.slice(0, 6).map((e) => <PhraseCard key={e.id} e={e} locale={locale} t={t} />)}
          </div>
        </section>
      )}

      {topics && topics.length > 0 && (
        <section aria-labelledby="culture" className="space-y-6">
          <SectionHead id="culture" title={t.home.cultureTitle} body={t.home.cultureBody} href={`/${locale}/culture`} more={t.home.seeAll} />
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {topics.slice(0, 8).map((topic) => (
              <li key={topic.slug}>
                <Link href={`/${locale}/culture/${topic.slug}`} className="block rounded-xl border bg-card p-4 hover:border-primary">
                  <span className="text-xs text-muted-foreground">{t.culture.categories[topic.category] ?? topic.category}</span>
                  <span className="mt-1 block font-medium">{topic.title}</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="rounded-2xl border bg-muted/40 p-6">
        <h2 className="mb-2 text-xl font-bold">{t.home.appTitle}</h2>
        <p className="text-muted-foreground">{t.home.appBody}</p>
      </section>
    </div>
  );
}

function SectionHead({ id, title, body, href, more }: { id: string; title: string; body?: string; href: string; more: string }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-2">
      <div>
        <h2 id={id} className="text-2xl font-bold">{title}</h2>
        {body && <p className="text-muted-foreground">{body}</p>}
      </div>
      <Link href={href} className={cn(buttonVariants({ variant: "link" }), "px-0")}>
        {more} <ArrowRight className="size-4 rtl:rotate-180" aria-hidden />
      </Link>
    </div>
  );
}
