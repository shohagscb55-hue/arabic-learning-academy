import type { MetadataRoute } from "next";

import { defaultLocale, locales, type Locale } from "@/i18n/config";
import { publicGet, type S } from "@/lib/public-api";
import { absolute } from "@/lib/site";

// Rendered per request (SITE_URL is read at runtime, and a build must not depend on the API); the API calls
// themselves are cached for a few minutes.
export const dynamic = "force-dynamic";

/** One entry per page and language that really has content in that language, with hreflang alternates. */
function entries(path: string, available: readonly Locale[], lastModified?: string, priority = 0.6): MetadataRoute.Sitemap {
  const languages = Object.fromEntries(available.map((l) => [l, absolute(`/${l}${path}`)]));
  return available.map((l) => ({
    url: absolute(`/${l}${path}`),
    lastModified: lastModified ? new Date(lastModified) : undefined,
    priority,
    alternates: { languages: { ...languages, "x-default": absolute(`/${defaultLocale}${path}`) } },
  }));
}

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const out: MetadataRoute.Sitemap = [];
  for (const [path, priority] of [["", 1], ["/courses", 0.9], ["/saudi", 0.8], ["/culture", 0.7], ["/about", 0.3]] as const) {
    out.push(...entries(path, locales, undefined, priority));
  }

  const courses = (await publicGet<S["PublicCourse"][]>("courses/", defaultLocale)) ?? [];
  for (const c of courses) {
    out.push(...entries(`/courses/${c.slug}`, locales, c.updated_at, 0.8));
    // has_translation is per language, so ask for the outline once per locale.
    const outlines = await Promise.all(locales.map(async (l) => [l, await publicGet<S["PublicCourseDetail"]>(`courses/${c.slug}/`, l)] as const));
    const lessons = new Map<number, { updated: string; langs: Locale[] }>();
    for (const [l, outline] of outlines) {
      for (const lesson of outline?.units.flatMap((u) => u.chapters.flatMap((ch) => ch.lessons)) ?? []) {
        const row = lessons.get(lesson.id) ?? { updated: lesson.updated_at, langs: [] };
        if (lesson.has_translation) row.langs.push(l);
        lessons.set(lesson.id, row);
      }
    }
    for (const [id, row] of lessons) out.push(...entries(`/lessons/${id}`, row.langs, row.updated, 0.7));
  }

  const topics = (await publicGet<S["PublicCultureTopic"][]>("culture/topics/", defaultLocale)) ?? [];
  for (const topic of topics) out.push(...entries(`/culture/${topic.slug}`, topic.available_languages, topic.updated_at, 0.5));
  return out;
}
