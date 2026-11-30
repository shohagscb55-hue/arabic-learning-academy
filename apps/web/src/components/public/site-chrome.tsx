import { Menu } from "lucide-react";
import Image from "next/image";
import Link from "next/link";

import { LocaleSwitcher } from "@/components/public/locale-switcher";
import { buttonVariants } from "@/components/ui/button";
import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/get-dictionary";
import { guestMode } from "@/lib/guest";
import { cn } from "@/lib/utils";

function navItems(locale: Locale, t: Dictionary) {
  return [
    { href: `/${locale}/courses`, label: t.nav.courses },
    { href: `/${locale}/saudi`, label: t.nav.saudi },
    { href: `/${locale}/culture`, label: t.nav.culture },
    { href: `/${locale}/about`, label: t.nav.about },
  ];
}

export function SiteHeader({ locale, t, locales }: { locale: Locale; t: Dictionary; locales: readonly Locale[] }) {
  const items = navItems(locale, t);
  const guest = guestMode();
  // Guest mode: no sign-in form; "start" (/register) signs the visitor in as a guest.
  const authLinks = guest
    ? [{ href: "/dashboard", label: t.nav.register }]
    : [{ href: "/login", label: t.nav.login }, { href: "/register", label: t.nav.register }];
  return (
    <header className="sticky top-0 z-30 border-b bg-background/90 backdrop-blur">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:p-2">{t.nav.home}</a>
      <div className="mx-auto flex h-16 max-w-6xl items-center gap-2 px-4 sm:gap-4 sm:px-6">
        <Link href={`/${locale}`} className="flex min-w-0 items-center gap-2 font-bold text-primary">
          <Image src="/logo-mark.png" alt="" width={40} height={40} priority className="size-10 rounded-lg" />
          <span className="truncate">{t.site.name}</span>
        </Link>
        <nav aria-label={t.nav.menu} className="hidden flex-1 items-center gap-1 md:flex">
          {items.map((i) => (
            <Link key={i.href} href={i.href} className={buttonVariants({ variant: "ghost", size: "sm" })}>{i.label}</Link>
          ))}
        </nav>
        <div className="ms-auto flex shrink-0 items-center gap-1 sm:gap-2">
          <LocaleSwitcher current={locale} locales={locales} label={t.nav.language} />
          {!guest && (
            <Link href="/login" className={cn(buttonVariants({ variant: "ghost", size: "sm" }), "hidden sm:inline-flex")}>
              {t.nav.login}
            </Link>
          )}
          <Link href={guest ? "/dashboard" : "/register"} className={cn(buttonVariants({ size: "sm" }), "hidden sm:inline-flex")}>
            {t.nav.register}
          </Link>
          <details className="relative md:hidden">
            <summary className={cn(buttonVariants({ variant: "ghost", size: "icon" }), "list-none")} aria-label={t.nav.menu}>
              <Menu className="size-5" />
            </summary>
            <nav aria-label={t.nav.menu}
                 className="absolute end-0 mt-2 flex w-56 flex-col rounded-lg border bg-popover p-2 shadow-lg">
              {[...items, ...authLinks].map((i) => (
                <Link key={i.href} href={i.href} className="rounded-md px-3 py-2 hover:bg-muted">{i.label}</Link>
              ))}
            </nav>
          </details>
        </div>
      </div>
    </header>
  );
}

export function SiteFooter({ locale, t }: { locale: Locale; t: Dictionary }) {
  return (
    <footer className="border-t bg-muted/40">
      <div className="mx-auto grid max-w-6xl gap-4 px-4 py-8 text-sm text-muted-foreground sm:px-6 md:grid-cols-[1fr_auto]">
        <div className="space-y-2">
          <p className="font-semibold text-foreground">{t.site.name}</p>
          <p>{t.footer.copyright}</p>
          <p>{t.footer.audio}</p>
        </div>
        <nav className="flex flex-wrap gap-x-4 gap-y-2 md:flex-col" aria-label={t.nav.menu}>
          {navItems(locale, t).map((i) => <Link key={i.href} href={i.href} className="hover:underline">{i.label}</Link>)}
        </nav>
        <p className="md:col-span-2">© {new Date().getFullYear()} {t.site.name}. {t.footer.rights}</p>
      </div>
    </footer>
  );
}
