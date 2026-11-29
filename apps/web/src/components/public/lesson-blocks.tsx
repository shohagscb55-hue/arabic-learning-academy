import { Lightbulb, RotateCcw } from "lucide-react";
import Link from "next/link";

import { AudioButton } from "@/components/audio-button";
import { LessonMarkdown } from "@/components/lesson-markdown";
import { meaning, PhraseCard, WordRow } from "@/components/public/content";
import { ArabicText } from "@/components/text";
import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/get-dictionary";
import type { S } from "@/lib/public-api";

/** Server-rendered lesson body for the public site. Exercise blocks are left out (practice needs an account). */
export function PublicLessonBlocks({ blocks, locale, t }: { blocks: S["LessonBlock"][]; locale: Locale; t: Dictionary }) {
  return (
    <div className="space-y-10">
      {blocks.map((b) => <PublicBlock key={b.id} b={b} locale={locale} t={t} />)}
    </div>
  );
}

function PublicBlock({ b, locale, t }: { b: S["LessonBlock"]; locale: Locale; t: Dictionary }) {
  switch (b.kind) {
    case "text":
    case "grammar":
      return (
        <section lang={b.body_language} className={b.kind === "grammar" ? "border-s-4 border-s-primary ps-4" : undefined}>
          {b.title && <h2 className="mb-2 text-2xl font-bold">{b.title}</h2>}
          <LessonMarkdown>{b.body}</LessonMarkdown>
        </section>
      );
    case "tip":
      return (
        <aside lang={b.body_language} className="flex gap-3 rounded-xl border bg-accent/50 p-4">
          <Lightbulb className="mt-1 size-5 shrink-0 text-primary" aria-hidden />
          <div className="min-w-0 flex-1">
            {b.title && <p className="font-semibold">{b.title}</p>}
            <LessonMarkdown>{b.body}</LessonMarkdown>
          </div>
        </aside>
      );
    case "vocabulary":
      return (
        <section>
          <h2 className="mb-2 text-2xl font-bold">{t.lesson.vocabulary}</h2>
          <ul className="divide-y rounded-xl border bg-card px-4">
            {b.vocabulary.map((w) => <WordRow key={w.id} w={w} locale={locale} t={t} />)}
          </ul>
        </section>
      );
    case "expressions":
      return (
        <section>
          <h2 className="mb-4 text-2xl font-bold">{t.lesson.expressions}</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {b.expressions.map((e) => <PhraseCard key={e.id} e={e} locale={locale} t={t} />)}
          </div>
        </section>
      );
    case "dialogue":
      if (!b.dialogue) return null;
      return (
        <section>
          <h2 className="mb-1 text-2xl font-bold">{t.lesson.dialogues}</h2>
          <p lang="bn" className="mb-4 text-muted-foreground">{b.dialogue.title_bn}</p>
          <ol className="space-y-3">
            {b.dialogue.lines.map((line) => (
              <li key={line.id} className="rounded-xl border bg-card p-4">
                <div className="flex items-start justify-between gap-3">
                  <span lang="bn" className="text-sm font-semibold text-muted-foreground">{line.speaker_bn}</span>
                  <AudioButton text={line.arabic} label={t.lesson.listen} size="icon-sm" />
                </div>
                <ArabicText size="md">{line.arabic}</ArabicText>
                <p lang="bn" className="bengali text-sm text-muted-foreground">{line.pronunciation_bn}</p>
                <p>{meaning(locale, line.meaning_bn, line.meaning_en)}</p>
              </li>
            ))}
          </ol>
        </section>
      );
    case "audio":
      return b.audio ? (
        <section className="flex items-center gap-3 rounded-xl border bg-card p-4">
          <AudioButton text={b.title} audio={[b.audio]} size="default" label={b.title || t.lesson.listen} />
          {b.body && <div className="min-w-0 flex-1"><LessonMarkdown>{b.body}</LessonMarkdown></div>}
        </section>
      ) : null;
    case "revision": {
      const lessons = b.review.filter((r) => r.words.length > 0);
      if (lessons.length === 0) return null;
      return (
        <section className="rounded-xl border bg-muted/40 p-4">
          <h2 className="mb-3 flex items-center gap-2 text-2xl font-bold"><RotateCcw className="size-5 text-primary" aria-hidden />{t.lesson.revision}</h2>
          <ul className="space-y-2">
            {lessons.map((r) => (
              <li key={r.id} className="rounded-lg border bg-card p-3">
                <Link href={`/${locale}/lessons/${r.id}`} className="font-medium hover:underline">{r.title}</Link>
                <p className="mt-1 flex flex-wrap gap-x-3 gap-y-1" dir="rtl" lang="ar">
                  {r.words.map((w) => <span key={w.id} className="arabic text-lg">{w.arabic}</span>)}
                </p>
              </li>
            ))}
          </ul>
        </section>
      );
    }
    default:
      return null;
  }
}
