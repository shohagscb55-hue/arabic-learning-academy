"use client";

import Link from "next/link";
import { useState } from "react";

import { ErrorState, LoadingState, PageHeader } from "@/components/states";
import { TypingProgressSection } from "@/components/typing-progress";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useApi, type Paginated } from "@/lib/api";
import { bnNum, CATEGORY_BN, STATUS_BN, topicBn } from "@/lib/labels";
import type { MonthlyReport, Note } from "@/lib/types";
import { cn } from "@/lib/utils";

type LessonProgress = { id: number; lesson: number; lesson_title_bn: string; course_slug: string; status: string; best_score_percent: number; updated_at: string };

const MONTHS_BN = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"];

function Big({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-muted/60 p-3">
      <p className="text-2xl font-bold">{value}</p>
      <p className="text-sm text-muted-foreground">{label}</p>
    </div>
  );
}

export default function ProgressPage() {
  const now = new Date();
  const [ym, setYm] = useState({ y: now.getFullYear(), m: now.getMonth() + 1 });
  const { data: r, error, isLoading, mutate } = useApi<MonthlyReport>(`progress/reports/monthly/?year=${ym.y}&month=${ym.m}`);
  const { data: lessons } = useApi<Paginated<LessonProgress>>("progress/lessons/?page_size=100");
  const { data: notes } = useApi<Paginated<Note>>("progress/notes/?page_size=20");

  function shift(d: number) {
    const m = ym.m + d;
    setYm(m < 1 ? { y: ym.y - 1, m: 12 } : m > 12 ? { y: ym.y + 1, m: 1 } : { y: ym.y, m });
  }
  const maxMin = r ? Math.max(1, ...Object.values(r.minutes_by_category)) : 1;

  return (
    <div className="space-y-6">
      <PageHeader titleAr="التَّقَدُّم" title="অগ্রগতি" description="মাসিক রিপোর্ট, সম্পন্ন পাঠ, দুর্বল বিষয় ও আপনার নোট।" />
      <div className="flex items-center gap-2">
        <Button variant="outline" size="sm" onClick={() => shift(-1)}>← আগের মাস</Button>
        <span className="min-w-36 text-center font-semibold">{MONTHS_BN[ym.m - 1]} {bnNum(ym.y)}</span>
        <Button variant="outline" size="sm" onClick={() => shift(1)} disabled={ym.y === now.getFullYear() && ym.m === now.getMonth() + 1}>পরের মাস →</Button>
      </div>

      {isLoading ? <LoadingState rows={3} /> : error || !r ? <ErrorState error={error} onRetry={() => mutate()} /> : (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Big label="সক্রিয় দিন" value={bnNum(r.active_days)} />
            <Big label="মোট মিনিট" value={bnNum(Math.round(r.total_minutes))} />
            <Big label="সম্পন্ন পাঠ" value={bnNum(r.lessons_completed)} />
            <Big label="সঠিক উত্তরের হার" value={r.accuracy_percent == null ? "—" : `${bnNum(r.accuracy_percent)}%`} />
            <Big label="লক্ষ্য পূরণের দিন" value={bnNum(r.goal_days_completed)} />
            <Big label="নতুন শব্দ" value={bnNum(r.words_learned)} />
            <Big label="উত্তর দেওয়া প্রশ্ন" value={bnNum(r.questions_answered)} />
            <Big label="আয়ত্তে আসা শব্দ (মোট)" value={bnNum(r.words_mastered_total)} />
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle className="text-lg">দক্ষতা অনুযায়ী সময়</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {Object.entries(r.minutes_by_category).map(([k, v]) => (
                  <div key={k} className="flex items-center gap-2 text-sm">
                    <span className="w-24 shrink-0">{CATEGORY_BN[k]}</span>
                    <div className="h-4 flex-1 overflow-hidden rounded bg-muted">
                      <div className="h-full rounded bg-emerald" style={{ width: `${(v / maxMin) * 100}%` }} />
                    </div>
                    <span className="w-14 text-right text-muted-foreground">{bnNum(Math.round(v))} মি.</span>
                  </div>
                ))}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-lg">দুর্বল বিষয় ও পরীক্ষা</CardTitle></CardHeader>
              <CardContent className="space-y-3 text-sm">
                {r.weak_topics.length ? (
                  <div className="flex flex-wrap gap-2">
                    {r.weak_topics.map((w) => (
                      <span key={w.topic} className="rounded-full bg-amber-100 px-3 py-1 text-amber-800 dark:bg-amber-950 dark:text-amber-200">{topicBn(w.topic)} — {bnNum(w.accuracy)}%</span>
                    ))}
                  </div>
                ) : <p className="text-muted-foreground">কোনো দুর্বল বিষয় পাওয়া যায়নি। 👍</p>}
                {r.exams.length ? r.exams.map((e, i) => (
                  <p key={i} className="flex justify-between"><span>{e.title_bn}</span><span className={e.passed ? "text-emerald" : "text-destructive"}>{bnNum(e.percent)}%</span></p>
                )) : <p className="text-muted-foreground">এই মাসে কোনো পরীক্ষা দেননি।</p>}
              </CardContent>
            </Card>
          </div>
        </>
      )}

      <TypingProgressSection />

      <Card>
        <CardHeader><CardTitle className="text-lg">পাঠের অবস্থা</CardTitle></CardHeader>
        <CardContent>
          {!lessons?.results.length ? <p className="text-sm text-muted-foreground">এখনো কোনো পাঠ শুরু করেননি।</p> : (
            <div className="divide-y">
              {lessons.results.map((l) => (
                <Link key={l.id} href={`/lessons/${l.lesson}`} className="flex items-center justify-between gap-2 py-2 text-sm hover:bg-muted/50">
                  <span>{l.lesson_title_bn}</span>
                  <span className={cn("shrink-0", l.status === "completed" ? "text-emerald" : "text-muted-foreground")}>
                    {STATUS_BN[l.status]}{l.best_score_percent > 0 && ` · ${bnNum(l.best_score_percent)}%`}
                  </span>
                </Link>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle className="text-lg">📝 সাম্প্রতিক নোট</CardTitle></CardHeader>
        <CardContent className="space-y-2">
          {!notes?.results.length ? <p className="text-sm text-muted-foreground">কোনো নোট নেই। পাঠ বা ভিডিও পাতায় নোট লিখতে পারবেন।</p> : notes.results.map((n) => (
            <div key={n.id} className="rounded-lg border p-3 text-sm">
              <p className="font-semibold">{n.title}</p>
              <p className="text-xs text-muted-foreground">{n.lesson_title_bn ?? n.video_title ?? ""}</p>
              <p dir="auto" className="line-clamp-3 whitespace-pre-line">{n.body}</p>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
