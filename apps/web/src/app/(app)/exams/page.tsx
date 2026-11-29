"use client";

import { CalendarCheck, ClipboardList } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorState, LoadingState, PageHeader } from "@/components/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { errorMessage, post, useApi, type Paginated } from "@/lib/api";
import { bnNum } from "@/lib/labels";
import type { Exam, ExamAttempt } from "@/lib/types";

export default function ExamsPage() {
  const router = useRouter();
  const { data: exams, error, isLoading, mutate } = useApi<Exam[]>("assessment/exams/");
  const { data: attempts } = useApi<Paginated<ExamAttempt>>("assessment/attempts/?page_size=20");
  const [busy, setBusy] = useState(false);

  async function weekly() {
    setBusy(true);
    try {
      const exam = await post<Exam>("assessment/exams/weekly/");
      router.push(`/exams/${exam.id}`);
    } catch (e) {
      toast.error(errorMessage(e));
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader titleAr="الاِخْتِبَارَات" title="পরীক্ষা" description="প্রতি সপ্তাহে একটি পরীক্ষা দিন। এই সপ্তাহের পাঠ ও আপনার দুর্বল বিষয় থেকে প্রশ্ন আসবে, আর প্রতিটি উত্তরের ব্যাখ্যা বাংলায় পাবেন।" />

      <Card className="border-emerald/40 bg-accent/40">
        <CardContent className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3">
            <CalendarCheck className="size-8 text-emerald" />
            <div>
              <p className="text-lg font-bold">সাপ্তাহিক পরীক্ষা</p>
              <p className="text-sm text-muted-foreground">২০টি পর্যন্ত প্রশ্ন · ৩০ মিনিট · পাস ৭০%</p>
            </div>
          </div>
          <Button size="lg" onClick={weekly} disabled={busy} className="bg-emerald text-emerald-foreground hover:bg-emerald/90">এই সপ্তাহের পরীক্ষা</Button>
        </CardContent>
      </Card>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">সব পরীক্ষা</h2>
        {isLoading ? <LoadingState rows={2} /> : error ? <ErrorState error={error} onRetry={() => mutate()} /> : !exams?.length ? (
          <p className="text-sm text-muted-foreground">এখনো কোনো পরীক্ষা নেই। উপরের সাপ্তাহিক পরীক্ষা দিয়ে শুরু করুন।</p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            {exams.map((e) => (
              <Card key={e.id} size="sm">
                <CardContent className="flex items-center justify-between gap-2">
                  <div>
                    <p className="font-semibold">{e.title_bn}</p>
                    <p className="text-xs text-muted-foreground">{bnNum(e.question_count)}টি প্রশ্ন{e.best_percent != null && ` · সেরা: ${bnNum(e.best_percent)}%`}</p>
                  </div>
                  <Link href={`/exams/${e.id}`} className={buttonVariants({ variant: "outline", size: "sm" })}>দিন</Link>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </section>

      <Card>
        <CardHeader><CardTitle className="flex items-center gap-2 text-lg"><ClipboardList /> আগের ফলাফল</CardTitle></CardHeader>
        <CardContent>
          {!attempts?.results.filter((a) => a.submitted_at).length ? (
            <p className="text-sm text-muted-foreground">এখনো কোনো পরীক্ষা জমা দেননি।</p>
          ) : (
            <div className="divide-y">
              {attempts.results.filter((a) => a.submitted_at).map((a) => (
                <div key={a.id} className="flex items-center justify-between py-2 text-sm">
                  <span>{a.exam_title_bn}</span>
                  <span className={a.passed ? "font-semibold text-emerald" : "font-semibold text-destructive"}>
                    {bnNum(a.percent)}% {a.passed ? "✓ পাস" : "✗"}
                  </span>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
