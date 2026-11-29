import Link from "next/link";

import { Pill } from "@/components/public/content";
import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/get-dictionary";
import type { S } from "@/lib/public-api";
import { fill } from "@/lib/site";

export function CourseCard({ course, locale, t }: { course: S["PublicCourse"]; locale: Locale; t: Dictionary }) {
  return (
    <Link href={`/${locale}/courses/${course.slug}`}
          className="group flex flex-col gap-3 rounded-xl border bg-card p-5 transition-colors hover:border-primary">
      <div className="flex items-start justify-between gap-3">
        <h3 className="text-lg font-semibold group-hover:text-primary">{course.title}</h3>
        {course.title_ar && <span lang="ar" dir="rtl" className="arabic text-lg text-muted-foreground">{course.title_ar}</span>}
      </div>
      {course.description && <p lang={locale === "en" ? undefined : "bn"} className="text-sm text-muted-foreground">{course.description}</p>}
      <div className="mt-auto flex flex-wrap gap-2">
        <Pill>{t.levels[course.level] ?? course.level}</Pill>
        <Pill>{fill(t.courses.lessons, { count: course.lesson_count })}</Pill>
        <Pill className={course.is_free ? "bg-accent text-accent-foreground" : ""}>{course.is_free ? t.courses.free : t.courses.premium}</Pill>
      </div>
    </Link>
  );
}
