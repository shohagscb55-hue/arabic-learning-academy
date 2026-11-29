import { ShieldCheck } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { Breadcrumbs, PageTitle, Pill } from "@/components/public/content";
import { hasLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/get-dictionary";
import { publicGet, type S } from "@/lib/public-api";
import { alternates, openGraph } from "@/lib/site";

export const revalidate = 300;

export async function generateMetadata({ params }: PageProps<"/[locale]/culture">): Promise<Metadata> {
  const { locale } = await params;
  if (!hasLocale(locale)) return {};
  const t = await getDictionary(locale);
  return {
    title: t.culture.title,
    description: t.culture.intro,
    alternates: alternates(locale, "/culture"),
    openGraph: openGraph(locale, "/culture", t.culture.title, t.culture.intro, t.site.name),
  };
}

export default async function CulturePage({ params }: PageProps<"/[locale]/culture">) {
  const { locale } = await params;
  if (!hasLocale(locale)) notFound();
  const t = await getDictionary(locale);
  const topics = (await publicGet<S["PublicCultureTopic"][]>("culture/topics/", locale)) ?? [];
  const sections = [
    { kind: "custom", title: t.culture.custom, items: topics.filter((x) => x.kind === "custom") },
    { kind: "legal", title: t.culture.legal, items: topics.filter((x) => x.kind === "legal") },
  ].filter((s) => s.items.length > 0);

  return (
    <>
      <Breadcrumbs items={[{ href: `/${locale}`, label: t.nav.home }, { label: t.culture.title }]} />
      <PageTitle title={t.culture.title} intro={t.culture.intro} />
      <div className="space-y-10">
        {sections.map((s) => (
          <section key={s.kind} aria-labelledby={`k-${s.kind}`} className="space-y-4">
            <h2 id={`k-${s.kind}`} className="text-2xl font-bold">{s.title}</h2>
            <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {s.items.map((topic) => (
                <li key={topic.slug}>
                  <Link href={`/${locale}/culture/${topic.slug}`} className="flex h-full flex-col gap-2 rounded-xl border bg-card p-4 hover:border-primary">
                    <span className="text-xs text-muted-foreground">{t.culture.categories[topic.category] ?? topic.category}</span>
                    <span className="font-semibold">{topic.title}</span>
                    {topic.title_ar && <span lang="ar" dir="rtl" className="arabic text-muted-foreground">{topic.title_ar}</span>}
                    {topic.kind === "legal" && (
                      <Pill className="mt-auto w-fit">
                        <ShieldCheck className="me-1 size-3.5" aria-hidden />
                        {topic.review_status === "verified" ? t.culture.verified : topic.review_status === "review_due" ? t.culture.reviewDue : t.culture.unverified}
                      </Pill>
                    )}
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </>
  );
}
