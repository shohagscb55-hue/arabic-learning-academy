"use client";

import Link from "next/link";
import { useState } from "react";

import { PracticeRunner } from "@/components/question-runner";
import { EmptyState, ErrorState, LoadingState, PageHeader } from "@/components/states";
import { buttonVariants } from "@/components/ui/button";
import { post, useApi } from "@/lib/api";
import type { Exercise, LessonDetail } from "@/lib/types";
import { cn } from "@/lib/utils";

type FinishResult = { correct: number; total: number; percent: number; passed: boolean; message_bn: string };

export function PracticeView({ id }: { id: string }) {
  const { data: lesson, error: lErr } = useApi<LessonDetail>(`curriculum/lessons/${id}/`);
  const exId = lesson?.exercises.find((e) => e.question_count > 0)?.id;
  const { data: exercise, error, isLoading, mutate } = useApi<Exercise>(exId ? `assessment/exercises/${exId}/` : null);
  const [finish, setFinish] = useState<FinishResult | null>(null);

  if (lErr) return <ErrorState error={lErr} />;
  if (!lesson || (exId && isLoading)) return <LoadingState rows={3} />;
  if (!exId) return <EmptyState title="এই পাঠে কোনো অনুশীলন নেই।" />;
  if (error || !exercise) return <ErrorState error={error} onRetry={() => mutate()} />;

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <PageHeader title={exercise.title_bn} description={exercise.instructions_bn} />
      <PracticeRunner
        questions={exercise.questions}
        onComplete={async () => setFinish(await post<FinishResult>(`assessment/exercises/${exercise.id}/finish/`))}
      />
      {finish && (
        <div className={cn("rounded-xl border-2 p-4", finish.passed ? "border-emerald bg-accent" : "border-amber-400 bg-amber-50 dark:bg-amber-950/30")}>
          <p className="font-semibold">{finish.message_bn}</p>
          <p className="text-sm text-muted-foreground">সর্বশেষ উত্তর অনুযায়ী ফলাফল: {finish.percent}%</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <Link href={`/lessons/${id}`} className={buttonVariants({ variant: "outline", size: "sm" })}>পাঠে ফিরে যান</Link>
            {finish.passed && lesson.neighbours.next && (
              <Link href={`/lessons/${lesson.neighbours.next}`} className={buttonVariants({ size: "sm" })}>পরের পাঠ</Link>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
