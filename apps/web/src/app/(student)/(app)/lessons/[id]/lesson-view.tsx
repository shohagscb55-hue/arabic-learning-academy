"use client";

import { ArrowLeft, ArrowRight, Bot, CheckCircle2, PencilLine } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { ExpressionCard, VocabCard } from "@/components/cards";
import { DialoguePractice } from "@/components/dialogue-practice";
import { LessonBlocks } from "@/components/lesson-blocks";
import { LessonMarkdown } from "@/components/lesson-markdown";
import { NotesPanel } from "@/components/notes-panel";
import { PageUploads } from "@/components/page-uploads";
import { ErrorState, LoadingState } from "@/components/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { errorMessage, post, useApi } from "@/lib/api";
import { bnNum, STATUS_BN } from "@/lib/labels";
import type { AIConversation, LessonDetail } from "@/lib/types";
import { cn } from "@/lib/utils";

const TRACK_HREF: Record<string, string> = {
  madinah: "/madinah", bayna_yadayk: "/bayna-yadayk", saudi: "/saudi", foundations: "/courses/foundations",
};

export function LessonView({ id }: { id: string }) {
  const router = useRouter();
  const { data: lesson, error, isLoading, mutate } = useApi<LessonDetail>(`lessons/${id}/`);
  const marked = useRef(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (lesson && lesson.status === "not_started" && !marked.current) {
      marked.current = true;
      void post("progress/lessons/mark/", { lesson: lesson.id, status: "in_progress" }).catch(() => undefined);
    }
  }, [lesson]);

  if (isLoading) return <LoadingState rows={5} />;
  if (error || !lesson) return <ErrorState error={error} onRetry={() => mutate()} />;

  const exercise = lesson.exercises.find((e) => e.question_count > 0);
  const textbook = lesson.course.track === "madinah" || lesson.course.track === "bayna_yadayk";

  async function teachMe() {
    setBusy(true);
    try {
      const conv = await post<AIConversation>("ai/conversations/", { mode: "lesson", lesson: lesson!.id });
      router.push(`/ai-teacher/${conv.id}`);
    } catch (e) {
      toast.error(errorMessage(e));
      setBusy(false);
    }
  }

  async function markDone() {
    try {
      await post("progress/lessons/mark/", { lesson: lesson!.id, status: "completed" });
      toast.success("পাঠ সম্পন্ন! 🎉");
      void mutate();
    } catch (e) {
      toast.error(errorMessage(e));
    }
  }

  return (
    <article className="space-y-6">
      <nav className="text-sm text-muted-foreground">
        <Link href={TRACK_HREF[lesson.course.track] ?? `/courses/${lesson.course.slug}`} className="hover:underline">
          {lesson.course.title_bn}
        </Link>{" "}
        › {lesson.course.unit_title_bn}
      </nav>
      <header className="space-y-2">
        {lesson.title_ar && <p dir="rtl" lang="ar" className="arabic text-3xl text-emerald">{lesson.title_ar}</p>}
        <h1 className="text-2xl font-bold sm:text-3xl">{lesson.title_bn}</h1>
        <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
          <span className={cn("rounded-full px-2.5 py-0.5", lesson.status === "completed" ? "bg-accent text-accent-foreground" : "bg-muted")}>
            {STATUS_BN[lesson.status]}
          </span>
          <span>⏱ প্রায় {bnNum(lesson.estimated_minutes)} মিনিট</span>
          {lesson.source_reference && <span>📖 {lesson.source_reference}</span>}
        </div>
      </header>

      <div className="flex flex-wrap gap-2">
        {exercise && (
          <Link href={`/lessons/${lesson.id}/practice`} className={cn(buttonVariants({ size: "lg" }), "bg-emerald text-emerald-foreground hover:bg-emerald/90")}>
            <PencilLine /> অনুশীলন করুন ({bnNum(exercise.question_count)}টি প্রশ্ন)
          </Link>
        )}
        <Button size="lg" variant="outline" onClick={teachMe} disabled={busy}>
          <Bot /> AI শিক্ষকের কাছে শিখুন
        </Button>
        {!exercise && lesson.status !== "completed" && (
          <Button size="lg" variant="secondary" onClick={markDone}><CheckCircle2 /> সম্পন্ন হিসেবে চিহ্নিত করুন</Button>
        )}
      </div>

      {(lesson.explanation || lesson.explanation_bn) && (
        <Card>
          <CardContent>
            <LessonMarkdown>{lesson.explanation || lesson.explanation_bn}</LessonMarkdown>
          </CardContent>
        </Card>
      )}

      {lesson.blocks.length > 0 ? (
        <LessonBlocks blocks={lesson.blocks} lessonId={lesson.id} />
      ) : (
        <LegacySections lesson={lesson} />
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <NotesPanel lesson={lesson.id} />
        {(textbook || lesson.is_own) && <PageUploads lesson={lesson.id} />}
      </div>

      <div className="flex justify-between gap-2 border-t pt-4">
        {lesson.neighbours.previous ? (
          <Link href={`/lessons/${lesson.neighbours.previous}`} className={buttonVariants({ variant: "outline" })}>
            <ArrowRight className="rotate-180" /> আগের পাঠ
          </Link>
        ) : <span />}
        {lesson.neighbours.next && (
          <Link href={`/lessons/${lesson.neighbours.next}`} className={buttonVariants({ variant: "outline" })}>
            পরের পাঠ <ArrowLeft className="rotate-180" />
          </Link>
        )}
      </div>
    </article>
  );
}

/** Lessons without blocks (learners' own textbook references): words, phrases and dialogues as lists. */
function LegacySections({ lesson }: { lesson: LessonDetail }) {
  return (
    <>
      {lesson.dialogues.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-xl font-bold">কথোপকথন অনুশীলন</h2>
          {lesson.dialogues.map((d) => <DialoguePractice key={d.id} dialogue={d} />)}
        </section>
      )}

      {lesson.vocabulary.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-xl font-bold">নতুন শব্দ ({bnNum(lesson.vocabulary.length)})</h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {lesson.vocabulary.map((w) => <VocabCard key={w.id} word={w} />)}
          </div>
        </section>
      )}

      {lesson.expressions.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-xl font-bold">বাক্য ও অভিব্যক্তি ({bnNum(lesson.expressions.length)})</h2>
          <div className="grid gap-3 lg:grid-cols-2">
            {lesson.expressions.map((e) => <ExpressionCard key={e.id} e={e} />)}
          </div>
        </section>
      )}
    </>
  );
}
