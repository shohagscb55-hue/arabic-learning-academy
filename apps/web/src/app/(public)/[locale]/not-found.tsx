import Link from "next/link";
import { locale as rootLocale } from "next/root-params";

import { buttonVariants } from "@/components/ui/button";
import { defaultLocale, hasLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/get-dictionary";

export default async function PublicNotFound() {
  const raw = await rootLocale();
  const locale = raw && hasLocale(raw) ? raw : defaultLocale;
  const t = await getDictionary(locale);
  return (
    <div className="mx-auto max-w-xl space-y-4 py-16 text-center">
      <h1 className="text-3xl font-bold">{t.notFound.title}</h1>
      <p className="text-muted-foreground">{t.notFound.body}</p>
      <Link href={`/${locale}`} className={buttonVariants()}>{t.notFound.home}</Link>
    </div>
  );
}
