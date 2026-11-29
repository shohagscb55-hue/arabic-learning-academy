import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { Breadcrumbs, PageTitle } from "@/components/public/content";
import { buttonVariants } from "@/components/ui/button";
import { hasLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/get-dictionary";
import { alternates, openGraph } from "@/lib/site";

export async function generateMetadata({ params }: PageProps<"/[locale]/about">): Promise<Metadata> {
  const { locale } = await params;
  if (!hasLocale(locale)) return {};
  const t = await getDictionary(locale);
  return {
    title: t.about.title,
    description: t.about.paragraphs[0],
    alternates: alternates(locale, "/about"),
    openGraph: openGraph(locale, "/about", t.about.title, t.about.paragraphs[0], t.site.name),
  };
}

export default async function AboutPage({ params }: PageProps<"/[locale]/about">) {
  const { locale } = await params;
  if (!hasLocale(locale)) notFound();
  const t = await getDictionary(locale);
  return (
    <article className="mx-auto max-w-3xl">
      <Breadcrumbs items={[{ href: `/${locale}`, label: t.nav.home }, { label: t.about.title }]} />
      <PageTitle title={t.about.title} />
      <div className="space-y-4 text-lg leading-relaxed">
        {t.about.paragraphs.map((p) => <p key={p}>{p}</p>)}
      </div>
      <Link href="/register" className={buttonVariants({ size: "lg", className: "mt-8" })}>{t.nav.register}</Link>
    </article>
  );
}
