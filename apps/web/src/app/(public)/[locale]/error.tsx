"use client";

import { usePathname } from "next/navigation";

import { Button } from "@/components/ui/button";
import { defaultLocale, hasLocale } from "@/i18n/config";
import { errorStrings } from "@/i18n/client-strings";

/** Shown when the API is down and no cached copy of the page exists yet. */
export default function PublicError({ retry }: { error: unknown; retry: () => void }) {
  const segment = usePathname()?.split("/")[1] ?? "";
  const s = errorStrings[hasLocale(segment) ? segment : defaultLocale];
  return (
    <div role="alert" className="mx-auto max-w-xl space-y-4 py-16 text-center">
      <h1 className="text-2xl font-bold">{s.title}</h1>
      <p className="text-muted-foreground">{s.body}</p>
      <Button onClick={() => retry()}>{s.retry}</Button>
    </div>
  );
}
