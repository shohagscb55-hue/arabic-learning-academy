import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { Breadcrumbs, JsonLd, PageTitle } from "@/components/public/content";
import { CourseCard } from "@/components/public/course-card";
import { hasLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/get-dictionary";
import { publicGet, type S } from "@/lib/public-api";
import { absolute, alternates, openGraph } from "@/lib/site";

export const revalidate = 300;

export async function generateMetadata({ params }: PageProps<"/[locale]/courses">): Promise<Metadata> {
  const { locale } = await params;
  if (!hasLocale(locale)) return {};
  const t = await getDictionary(locale);
  return {
    title: t.courses.title,
    description: t.courses.intro,
    alternates: alternates(locale, "/courses"),
    openGraph: openGraph(locale, "/courses", t.courses.title, t.courses.intro, t.site.name),
  };
}

export default async function CoursesPage({ params }: PageProps<"/[locale]/courses">) {
  const { locale } = await params;
  if (!hasLocale(locale)) notFound();
  const t = await getDictionary(locale);
  const courses = (await publicGet<S["PublicCourse"][]>("courses/", locale)) ?? [];
  return (
    <>
      <Breadcrumbs items={[{ href: `/${locale}`, label: t.nav.home }, { label: t.courses.title }]} />
      <PageTitle title={t.courses.title} intro={t.courses.intro} />
      <div className="grid gap-4 sm:grid-cols-2">
        {courses.map((c) => <CourseCard key={c.slug} course={c} locale={locale} t={t} />)}
      </div>
      <JsonLd data={{
        "@context": "https://schema.org",
        "@type": "ItemList",
        itemListElement: courses.map((c, i) => ({ "@type": "ListItem", position: i + 1, url: absolute(`/${locale}/courses/${c.slug}`), name: c.title })),
      }} />
    </>
  );
}
