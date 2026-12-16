"use client";

import { CheckCircle2, Circle, Keyboard, Timer } from "lucide-react";
import Link from "next/link";

import { ErrorState, LoadingState, PageHeader } from "@/components/states";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useApi } from "@/lib/api";
import type { components } from "@/lib/api-schema";
import { bnNum } from "@/lib/labels";

type Lesson = components["schemas"]["TypingLesson"];

/** The 8-level typing course: alphabet → letters & keyboard rows → words → phrases → sentences → free typing. */
export default function TypingLessonsPage() {
  const { data, error, isLoading, mutate } = useApi<Lesson[]>("typing/lessons/");

  const levels = new Map<number, Lesson[]>();
  for (const l of data ?? []) levels.set(l.level, [...(levels.get(l.level) ?? []), l]);
  const done = (data ?? []).filter((l) => l.progress?.completed).length;

  return (
    <div className="space-y-6">
      <PageHeader
        title="টাইপিং পাঠ"
        titleAr="دُرُوسُ الْكِتَابَةِ"
        description="৮টি স্তরে ধাপে ধাপে আরবি টাইপ শিখুন — বর্ণমালা থেকে পুরো বাক্য পর্যন্ত।"
        actions={
          <div className="flex flex-wrap gap-2">
            <Link href="/typing/test" className={buttonVariants()}><Timer /> টাইপিং টেস্ট</Link>
            <Link href="/typing" className={buttonVariants({ variant: "outline" })}><Keyboard /> মুক্ত টাইপিং</Link>
          </div>
        }
      />
      {isLoading && <LoadingState />}
      {error && <ErrorState error={error} onRetry={() => mutate()} />}
      {data && (
        <p className="bengali text-sm text-muted-foreground">
          শেষ করেছেন: {bnNum(done)} / {bnNum(data.length)} পাঠ। কোনো পাঠ ৯০% বা বেশি নির্ভুলভাবে শেষ করলে ✓ চিহ্ন পাবেন।
        </p>
      )}
      {[...levels].map(([level, lessons]) => (
        <Card key={level}>
          <CardHeader>
            <CardTitle className="bengali">স্তর {bnNum(level)}: {lessons[0].level_label}</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {lessons.map((l) => (
              <Link key={l.id} href={l.target_text ? `/typing/lessons/${l.id}` : "/typing"}
                    className="flex items-start gap-3 rounded-lg border p-3 transition-colors hover:bg-muted">
                {l.progress?.completed
                  ? <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-emerald-600" aria-label="শেষ" />
                  : <Circle className="mt-0.5 size-5 shrink-0 text-muted-foreground" aria-label="বাকি" />}
                <div className="min-w-0 space-y-1">
                  <p className="bengali font-medium">{l.title_bn}</p>
                  {l.target_text && (
                    <p lang="ar" dir="rtl" className="arabic truncate text-lg text-muted-foreground">{l.target_text}</p>
                  )}
                  {l.progress && (
                    <p className="bengali text-xs text-muted-foreground">
                      সেরা: {bnNum(l.progress.best_speed)} শব্দ/মিনিট · {bnNum(l.progress.best_accuracy)}% নির্ভুল ·
                      {" "}{bnNum(l.progress.attempts)} বার
                    </p>
                  )}
                </div>
              </Link>
            ))}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
