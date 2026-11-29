"use client";

import { BookmarkCheck, CalendarClock, CheckCircle2, RotateCcw, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { PracticeRunner } from "@/components/question-runner";
import { EmptyState, ErrorState, LoadingState, PageHeader } from "@/components/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useApi } from "@/lib/api";
import { bnNum, topicBn } from "@/lib/labels";
import type { Revision } from "@/lib/types";

const BOX_BN = ["", "নতুন ভুল", "২য় ধাপ", "৩য় ধাপ", "৪র্থ ধাপ", "শেষ ধাপ"];

function formatDate(iso: string) {
  return new Intl.DateTimeFormat("bn-BD", { day: "numeric", month: "long" }).format(new Date(`${iso}T00:00:00`));
}

export default function RevisionPage() {
  const { data, error, isLoading, mutate } = useApi<Revision>("revision/?limit=10");
  const [running, setRunning] = useState(false);
  const [finished, setFinished] = useState(false);

  if (isLoading) return <LoadingState rows={3} />;
  if (error || !data) return <ErrorState error={error} onRetry={() => mutate()} />;

  if (running && data.questions.length > 0) {
    return (
      <div className="mx-auto max-w-3xl space-y-4">
        <PageHeader title="রিভিশন" description="আগে ভুল হওয়া প্রশ্ন। সঠিক হলে প্রশ্নটি পরের ধাপে যাবে, ভুল হলে আবার কাল আসবে।" />
        <PracticeRunner
          questions={data.questions.map((q) => q.question)}
          onComplete={async () => {
            setRunning(false);
            setFinished(true);
            await mutate();
          }}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="রিভিশন"
        titleAr="المُرَاجَعَة"
        description="যে প্রশ্নে ভুল হয়েছিল সেগুলো ১, ২, ৪, ৮ ও ১৬ দিন পর পর আবার আসে — এভাবে মনে থাকে দীর্ঘদিন।"
      />

      {finished && (
        <div role="status" className="flex items-center gap-2 rounded-xl border-2 border-emerald bg-accent p-4 font-medium">
          <CheckCircle2 className="size-5 text-emerald" /> এই দফার রিভিশন শেষ। শাবাশ!
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="আজকের প্রশ্ন" value={bnNum(data.due_questions)} />
        <Stat label="আজকের শব্দ" value={bnNum(data.due_words)} />
        <Stat label="রিভিশনে আছে" value={bnNum(data.in_revision)} />
        <Stat label="আয়ত্ত হয়েছে" value={bnNum(data.mastered)} />
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2"><RotateCcw className="size-5 text-primary" /> আজকের প্রশ্ন</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {data.questions.length > 0 ? (
            <>
              <ul className="divide-y rounded-lg border">
                {data.questions.map(({ question: q, box, lapses }) => (
                  <li key={q.id} className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
                    <span className="min-w-0 flex-1 truncate">{q.prompt_bn}</span>
                    <span className="shrink-0 text-muted-foreground">{BOX_BN[box] ?? ""}{lapses > 1 ? ` · ${bnNum(lapses)} বার ভুল` : ""}</span>
                  </li>
                ))}
              </ul>
              <Button size="lg" onClick={() => { setFinished(false); setRunning(true); }}>
                রিভিশন শুরু করুন ({bnNum(data.questions.length)}টি প্রশ্ন)
              </Button>
              {data.due_questions > data.questions.length && (
                <p className="text-sm text-muted-foreground">আরও {bnNum(data.due_questions - data.questions.length)}টি প্রশ্ন পরের দফায় আসবে।</p>
              )}
            </>
          ) : (
            <EmptyState title="আজ কোনো প্রশ্ন রিভিশনের জন্য বাকি নেই।">
              {data.next_due_date ? (
                <p className="flex items-center justify-center gap-1"><CalendarClock className="size-4" /> পরের রিভিশন: {formatDate(data.next_due_date)}</p>
              ) : (
                <p>অনুশীলনে কোনো প্রশ্ন ভুল হলে সেটি এখানে আসবে।</p>
              )}
            </EmptyState>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><BookmarkCheck className="size-5 text-primary" /> শব্দ রিভিশন</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <p className="text-muted-foreground">
              {data.due_words > 0 ? `জমানো শব্দের মধ্যে আজ ${bnNum(data.due_words)}টি রিভিশনের সময় হয়েছে।` : "আজ কোনো জমানো শব্দ রিভিশনের জন্য বাকি নেই।"}
            </p>
            <Link href="/vocabulary" className={buttonVariants({ variant: "outline" })}>শব্দভান্ডারে যান</Link>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><TriangleAlert className="size-5 text-amber-500" /> দুর্বল বিষয়</CardTitle>
          </CardHeader>
          <CardContent>
            {data.weak_topics.length > 0 ? (
              <ul className="space-y-2">
                {data.weak_topics.map((w) => (
                  <li key={w.topic} className="flex justify-between gap-2 text-sm">
                    <span>{topicBn(w.topic)}</span>
                    <span className="text-muted-foreground">{bnNum(w.accuracy)}% সঠিক · {bnNum(w.answered)}টি উত্তর</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted-foreground">গত ৩০ দিনে কোনো দুর্বল বিষয় পাওয়া যায়নি।</p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <Card size="sm">
      <CardContent>
        <p className="text-2xl font-bold">{value}</p>
        <p className="text-sm text-muted-foreground">{label}</p>
      </CardContent>
    </Card>
  );
}
