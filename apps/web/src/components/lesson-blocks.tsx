"use client";

import { BookOpenCheck, Lightbulb, PencilLine, RotateCcw, ScrollText } from "lucide-react";
import Link from "next/link";

import { AudioButton } from "@/components/audio-button";
import { ExpressionCard, VocabCard } from "@/components/cards";
import { DialoguePractice } from "@/components/dialogue-practice";
import { LessonMarkdown } from "@/components/lesson-markdown";
import { ArabicText } from "@/components/text";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { bnNum } from "@/lib/labels";
import type { LessonBlock } from "@/lib/types";
import { cn } from "@/lib/utils";

/** Renders a lesson body block by block (student area, Bengali UI). */
export function LessonBlocks({ blocks, lessonId }: { blocks: LessonBlock[]; lessonId: number }) {
  return (
    <div className="space-y-6">
      {blocks.map((b) => <Block key={b.id} block={b} lessonId={lessonId} />)}
    </div>
  );
}

function Heading({ children }: { children: React.ReactNode }) {
  return <h2 className="text-xl font-bold">{children}</h2>;
}

function Block({ block: b, lessonId }: { block: LessonBlock; lessonId: number }) {
  switch (b.kind) {
    case "text":
    case "grammar":
      return (
        <Card className={cn(b.kind === "grammar" && "border-s-4 border-s-primary")}>
          <CardContent className="space-y-2">
            {b.title && (
              <h2 className="flex items-center gap-2 text-xl font-bold">
                {b.kind === "grammar" && <ScrollText className="size-5 text-primary" aria-hidden />}
                {b.title}
              </h2>
            )}
            <div lang={b.body_language}><LessonMarkdown>{b.body}</LessonMarkdown></div>
          </CardContent>
        </Card>
      );
    case "tip":
      return (
        <aside className="flex gap-3 rounded-xl border border-emerald/40 bg-accent/60 p-4">
          <Lightbulb className="mt-1 size-5 shrink-0 text-emerald" aria-hidden />
          <div className="min-w-0 flex-1" lang={b.body_language}>
            {b.title && <p className="font-semibold">{b.title}</p>}
            <LessonMarkdown>{b.body}</LessonMarkdown>
          </div>
        </aside>
      );
    case "vocabulary":
      return (
        <section className="space-y-3">
          <Heading>{b.title || "নতুন শব্দ"} ({bnNum(b.vocabulary.length)})</Heading>
          {b.body && <LessonMarkdown>{b.body}</LessonMarkdown>}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {b.vocabulary.map((w) => <VocabCard key={w.id} word={w} />)}
          </div>
        </section>
      );
    case "expressions":
      return (
        <section className="space-y-3">
          <Heading>{b.title || "বাক্য ও অভিব্যক্তি"} ({bnNum(b.expressions.length)})</Heading>
          {b.body && <LessonMarkdown>{b.body}</LessonMarkdown>}
          <div className="grid gap-3 lg:grid-cols-2">
            {b.expressions.map((e) => <ExpressionCard key={e.id} e={e} />)}
          </div>
        </section>
      );
    case "dialogue":
      if (!b.dialogue) return null;
      return (
        <section className="space-y-3">
          <Heading>{b.title || "কথোপকথন"}</Heading>
          {b.body && <LessonMarkdown>{b.body}</LessonMarkdown>}
          <DialoguePractice dialogue={b.dialogue} />
        </section>
      );
    case "audio":
      if (!b.audio) return null;
      return (
        <section className="flex items-center gap-3 rounded-xl border bg-card p-4">
          <AudioButton text={b.title} audio={[b.audio]} size="default" label={b.title || "শুনুন"} />
          {b.body && <div className="min-w-0 flex-1"><LessonMarkdown>{b.body}</LessonMarkdown></div>}
        </section>
      );
    case "revision":
      return <RevisionBlock block={b} />;
    case "exercise":
      if (!b.exercise || b.exercise.question_count === 0) return null;
      return (
        <section className="flex flex-wrap items-center justify-between gap-3 rounded-xl border-2 border-emerald/40 bg-card p-4">
          <div>
            <h2 className="flex items-center gap-2 text-lg font-bold"><PencilLine className="size-5 text-emerald" aria-hidden />{b.title || "অনুশীলন"}</h2>
            <p className="text-sm text-muted-foreground">{bnNum(b.exercise.question_count)}টি প্রশ্ন · প্রতিটি উত্তরের সাথে সাথে বাংলায় ব্যাখ্যা</p>
          </div>
          <Link href={`/lessons/${lessonId}/practice`} className={cn(buttonVariants({ size: "lg" }), "bg-emerald text-emerald-foreground hover:bg-emerald/90")}>
            শুরু করুন
          </Link>
        </section>
      );
    default:
      return null;
  }
}

function RevisionBlock({ block: b }: { block: LessonBlock }) {
  const total = b.review.reduce((n, r) => n + r.words.length, 0);
  if (total === 0) return null;
  return (
    <section className="space-y-3 rounded-xl border bg-muted/40 p-4">
      <h2 className="flex items-center gap-2 text-xl font-bold"><RotateCcw className="size-5 text-primary" aria-hidden />{b.title || "রিভিশন"}</h2>
      {b.body && <LessonMarkdown>{b.body}</LessonMarkdown>}
      <div className="space-y-2">
        {b.review.map((r) => (
          <details key={r.id} className="rounded-lg border bg-card">
            <summary className="flex cursor-pointer items-center justify-between gap-2 px-3 py-2 font-medium">
              <span className="flex items-center gap-2"><BookOpenCheck className="size-4 text-muted-foreground" aria-hidden />{r.title}</span>
              <span className="text-sm text-muted-foreground">{bnNum(r.words.length)}টি শব্দ</span>
            </summary>
            <ul className="divide-y border-t px-3">
              {r.words.map((w) => (
                <li key={w.id} className="flex items-center gap-3 py-2">
                  <AudioButton text={w.arabic} audio={w.audio} size="icon-sm" />
                  <details className="min-w-0 flex-1">
                    <summary className="cursor-pointer text-sm text-muted-foreground">অর্থ দেখুন</summary>
                    <p className="font-medium">{w.meaning_bn}</p>
                    <p className="text-sm text-muted-foreground">{w.pronunciation_bn}</p>
                  </details>
                  <ArabicText size="sm" className="text-end">{w.arabic}</ArabicText>
                </li>
              ))}
            </ul>
            <div className="border-t px-3 py-2">
              <Link href={`/lessons/${r.id}`} className="text-sm text-emerald underline">পাঠটি আবার খুলুন</Link>
            </div>
          </details>
        ))}
      </div>
    </section>
  );
}
