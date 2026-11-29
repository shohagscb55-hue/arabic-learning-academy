import { Clock } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { Breadcrumbs, breadcrumbLd, JsonLd, PageTitle, Pill } from "@/components/public/content";
import { hasLocale, type Locale } from "@/i18n/config";
import { getDictionary } from "@/i18n/get-dictionary";
import { publicGet, type S } from "@/lib/public-api";
import { absolute, alternates, fill, openGraph } from "@/lib/site";

export const revalidate = 300;

export function generateStaticParams() {
  return [];
}

const getCourse = cache((slug: string, locale: Locale) => publicGet<S["PublicCourseDetail"]>(`courses/${encodeURIComponent(slug)}/`, locale));

export async function generateMetadata({ params }: PageProps<"/[locale]/courses/[slug]">): Promise<Metadata> {
  const { locale, slug } = await params;
  if (!hasLocale(locale)) return {};
  const [t, course] = await Promise.all([getDictionary(locale), getCourse(slug, locale)]);
  if (!course) return {};
  const path = `/courses/${course.slug}`;
  return {
    title: course.title,
    description: course.description || t.courses.intro,
    alternates: alternates(locale, path),
    openGraph: openGraph(locale, path, course.title, course.description || t.courses.intro, t.site.name),
  };
}

export default async function CoursePage({ params }: PageProps<"/[locale]/courses/[slug]">) {
  const { locale, slug } = await params;
  if (!hasLocale(locale)) notFound();
  const [t, course] = await Promise.all([getDictionary(locale), getCourse(slug, locale)]);
  if (!course) notFound();
  const lessons = course.units.flatMap((u) => u.chapters.flatMap((c) => c.lessons));
  const url = absolute(`/${locale}/courses/${course.slug}`);

  return (
    <>
      <Breadcrumbs items={[{ href: `/${locale}`, label: t.nav.home }, { href: `/${locale}/courses`, label: t.courses.title }, { label: course.title }]} />
      <PageTitle title={course.title} intro={course.description} />
      <div className="mb-8 flex flex-wrap gap-2">
        {course.title_ar && <span lang="ar" dir="rtl" className="arabic me-2 text-xl text-muted-foreground">{course.title_ar}</span>}
        <Pill>{t.levels[course.level] ?? course.level}</Pill>
        <Pill>{fill(t.courses.lessons, { count: course.lesson_count })}</Pill>
        <Pill>{course.is_free ? t.courses.free : t.courses.premium}</Pill>
      </div>

      <h2 className="mb-4 text-2xl font-bold">{t.courses.outline}</h2>
      {lessons.length === 0 && <p className="text-muted-foreground">{t.courses.empty}</p>}
      <div className="space-y-8">
        {course.units.map((unit) => (
          <section key={unit.id} aria-labelledby={`unit-${unit.id}`} className="space-y-4">
            <h3 id={`unit-${unit.id}`} className="text-xl font-semibold">{unit.title}</h3>
            {unit.chapters.filter((ch) => ch.lessons.length > 0).map((ch) => (
              <div key={ch.id} className="rounded-xl border bg-card">
                <h4 className="border-b px-4 py-3 font-medium">{ch.title}</h4>
                <ol className="divide-y">
                  {ch.lessons.map((l) => (
                    <li key={l.id}>
                      <Link href={`/${locale}/lessons/${l.id}`} className="flex items-center gap-3 px-4 py-3 hover:bg-muted/60">
                        <span className="min-w-0 flex-1">
                          <span className="block font-medium">{l.title}</span>
                          <span className="text-xs text-muted-foreground">{t.skills[l.skill] ?? l.skill}
                            {!l.has_translation && <> · {t.courses.notTranslated}</>}</span>
                        </span>
                        {l.title_ar && <span lang="ar" dir="rtl" className="arabic hidden text-lg text-muted-foreground sm:inline">{l.title_ar}</span>}
                        <span className="flex items-center gap-1 text-xs text-muted-foreground"><Clock className="size-3.5" aria-hidden />{l.estimated_minutes} {t.courses.minutes}</span>
                      </Link>
                    </li>
                  ))}
                </ol>
              </div>
            ))}
          </section>
        ))}
      </div>

      <JsonLd data={{
        "@context": "https://schema.org",
        "@type": "Course",
        name: course.title,
        description: course.description,
        url,
        inLanguage: "bn",
        educationalLevel: course.level,
        isAccessibleForFree: course.is_free,
        provider: { "@type": "Organization", name: t.site.name, url: absolute(`/${locale}`) },
        hasPart: lessons.map((l) => ({ "@type": "LearningResource", name: l.title, url: absolute(`/${locale}/lessons/${l.id}`) })),
      }} />
      <JsonLd data={breadcrumbLd([
        { name: t.nav.home, url: absolute(`/${locale}`) },
        { name: t.courses.title, url: absolute(`/${locale}/courses`) },
        { name: course.title, url },
      ])} />
    </>
  );
}
