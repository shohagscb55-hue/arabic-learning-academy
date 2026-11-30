import type { Metadata, Viewport } from "next";
import { notFound } from "next/navigation";

import { Providers } from "@/components/providers";
import { SiteFooter, SiteHeader } from "@/components/public/site-chrome";
import { dirOf, hasLocale, locales } from "@/i18n/config";
import { getDictionary } from "@/i18n/get-dictionary";
import { fontVariables } from "@/lib/fonts";
import { alternates, siteUrl } from "@/lib/site";

import "../../globals.css";

// Pages are rendered on first visit and then cached (ISR); nothing is fetched during `next build`.
export function generateStaticParams() {
  return [];
}

export async function generateMetadata({ params }: LayoutProps<"/[locale]">): Promise<Metadata> {
  const { locale } = await params;
  if (!hasLocale(locale)) return {};
  const t = await getDictionary(locale);
  return {
    metadataBase: new URL(siteUrl()),
    title: { default: `${t.site.name} — ${t.site.tagline}`, template: `%s · ${t.site.name}` },
    description: t.site.description,
    applicationName: t.site.name,
    alternates: alternates(locale, ""),
    formatDetection: { telephone: false },
    openGraph: { siteName: t.site.name, images: [{ url: "/og-logo.png", width: 1200, height: 630, alt: t.site.name }] },
  };
}

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#1b2a4a" },
    { media: "(prefers-color-scheme: dark)", color: "#0f1626" },
  ],
};

/** Root layout of the public website: one per language, with the right lang/dir on <html>. */
export default async function PublicLayout({ children, params }: LayoutProps<"/[locale]">) {
  const { locale } = await params;
  if (!hasLocale(locale)) notFound();
  const t = await getDictionary(locale);
  return (
    <html lang={locale} dir={dirOf(locale)} suppressHydrationWarning
          className={`${fontVariables} h-full antialiased ${locale === "ar" ? "locale-ar" : ""}`}>
      <body className="flex min-h-full flex-col">
        <Providers>
          <SiteHeader locale={locale} t={t} locales={locales} />
          <main id="main" className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6">{children}</main>
          <SiteFooter locale={locale} t={t} />
        </Providers>
      </body>
    </html>
  );
}
