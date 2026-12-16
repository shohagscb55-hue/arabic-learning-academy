"use client";

import { ArrowLeft, BookmarkCheck, Flame, Target, Trophy } from "lucide-react";
import Link from "next/link";

import { VocabCard } from "@/components/cards";
import { useUser } from "@/components/providers";
import { ErrorState, LoadingState, PageHeader } from "@/components/states";
import { TypingProgressCard } from "@/components/typing-progress";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { useApi } from "@/lib/api";
import { bnNum, CATEGORY_BN, topicBn } from "@/lib/labels";
import type { Dashboard, Revision } from "@/lib/types";
import { cn } from "@/lib/utils";

const DAY_BN = ["রবি", "সোম", "মঙ্গল", "বুধ", "বৃহঃ", "শুক্র", "শনি"];

function Stat({ icon: Icon, label, value, tone }: { icon: typeof Flame; label: string; value: string; tone: string }) {
  return (
    <Card size="sm">
      <CardContent className="flex items-center gap-3">
        <span className={cn("flex size-11 items-center justify-center rounded-xl", tone)}>
          <Icon className="size-5" />
        </span>
        <div>
          <p className="text-2xl font-bold leading-tight">{value}</p>
          <p className="text-sm text-muted-foreground">{label}</p>
        </div>
      </CardContent>
    </Card>
  );
}

export default function DashboardPage() {
  const { user } = useUser();
  const { data, error, isLoading, mutate } = useApi<Dashboard>("progress/dashboard/");
  const { data: revision } = useApi<Revision>("revision/?limit=1");

  if (isLoading) return <LoadingState rows={4} />;
  if (error || !data) return <ErrorState error={error} onRetry={() => mutate()} />;

  const { today, streak } = data;
  return (
    <div className="space-y-6">
      <PageHeader
        titleAr="السَّلَامُ عَلَيْكُم"
        title={`আস-সালামু আলাইকুম, ${user?.display_name || user?.username || ""}!`}
        description="আজকের লক্ষ্য পূরণ করুন — প্রতিদিন অল্প অল্প শিখলেই আরবি সহজ হয়ে যাবে।"
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat icon={Flame} label="দিনের ধারা" value={`${bnNum(streak.current)} দিন`} tone="bg-orange-100 text-orange-600 dark:bg-orange-950 dark:text-orange-300" />
        <Stat icon={Target} label="আজকের লক্ষ্য" value={`${bnNum(today.percent)}%`} tone="bg-accent text-accent-foreground" />
        <Stat icon={Trophy} label="সম্পন্ন পাঠ" value={bnNum(data.lessons_completed)} tone="bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300" />
        <Link href="/revision" className="rounded-xl focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none">
          <Stat icon={BookmarkCheck} label="আজকের রিভিশন" value={bnNum(data.words_due + (revision?.due_questions ?? 0))} tone="bg-secondary text-secondary-foreground" />
        </Link>
      </div>

      <div className="grid gap-4 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <CardHeader>
            <CardTitle>আজকের পরিকল্পনা ({bnNum(Object.values(today.targets).reduce((a, b) => a + b, 0))} মিনিট)</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {Object.entries(today.targets).map(([cat, target]) => {
              const done = today.minutes_done[cat] ?? 0;
              return (
                <div key={cat} className="space-y-1">
                  <div className="flex justify-between text-sm">
                    <span className="font-medium">{CATEGORY_BN[cat] ?? cat}</span>
                    <span className="text-muted-foreground">{bnNum(Math.min(Math.round(done), target))}/{bnNum(target)} মিনিট</span>
                  </div>
                  <Progress value={Math.min(100, (done / target) * 100)} aria-label={CATEGORY_BN[cat]} />
                </div>
              );
            })}
            <p className="pt-1 text-sm text-muted-foreground">
              আজ {bnNum(today.questions_answered)}টি প্রশ্নের উত্তর দিয়েছেন, {bnNum(today.questions_correct)}টি সঠিক।
            </p>
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>পরের পাঠ</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {data.next_lesson ? (
              <>
                <p className="text-sm text-muted-foreground">{data.next_lesson.course_title_bn}</p>
                <p className="text-xl font-semibold">{data.next_lesson.title_bn}</p>
                <p className="text-sm text-muted-foreground">প্রায় {bnNum(data.next_lesson.estimated_minutes)} মিনিট</p>
                <Link href={`/lessons/${data.next_lesson.id}`} className={cn(buttonVariants({ size: "lg" }), "w-full bg-emerald text-emerald-foreground hover:bg-emerald/90")}>
                  পাঠ শুরু করুন <ArrowLeft className="rotate-180" />
                </Link>
              </>
            ) : (
              <p>সব পাঠ শেষ! 🎉 রিভিশন ও AI শিক্ষকের সাথে অনুশীলন চালিয়ে যান।</p>
            )}
            <div className="flex items-end justify-between gap-1 pt-3" aria-label="গত ৭ দিনের অগ্রগতি">
              {data.week.map((d) => (
                <div key={d.date} className="flex flex-1 flex-col items-center gap-1">
                  <div className="flex h-16 w-full items-end overflow-hidden rounded bg-muted">
                    <div className="w-full rounded bg-emerald" style={{ height: `${Math.max(4, d.percent)}%` }} title={`${d.percent}%`} />
                  </div>
                  <span className="text-[0.7rem] text-muted-foreground">{DAY_BN[new Date(d.date).getDay()]}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      {data.weak_topics.length > 0 && (
        <Card className="border-amber-300 dark:border-amber-800">
          <CardHeader>
            <CardTitle>⚠️ যেগুলো আরও অনুশীলন দরকার</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {data.weak_topics.map((w) => (
              <span key={w.topic} className="rounded-full bg-amber-100 px-3 py-1 text-sm text-amber-800 dark:bg-amber-950 dark:text-amber-200">
                {topicBn(w.topic)} — {bnNum(w.accuracy)}% সঠিক
              </span>
            ))}
            <Link href="/ai-teacher" className={cn(buttonVariants({ variant: "outline", size: "sm" }))}>AI শিক্ষকের সাথে অনুশীলন</Link>
          </CardContent>
        </Card>
      )}

      <TypingProgressCard />

      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-bold">আজকের ৫টি শব্দ</h2>
          {data.words_due > 0 && (
            <Link href="/vocabulary?tab=review" className={cn(buttonVariants({ variant: "outline", size: "sm" }))}>
              রিভিশন করুন ({bnNum(data.words_due)})
            </Link>
          )}
        </div>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {data.daily_vocabulary.map((w) => (
            <VocabCard key={w.id} word={w} onSaved={() => mutate()} />
          ))}
        </div>
      </section>
    </div>
  );
}
