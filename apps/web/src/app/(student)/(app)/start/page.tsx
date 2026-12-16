"use client";

import { ArrowLeft, CheckCircle2 } from "lucide-react";
import Link from "next/link";

import { ErrorState, LoadingState, PageHeader } from "@/components/states";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { useApi } from "@/lib/api";
import { bnNum } from "@/lib/labels";
import type { Course } from "@/lib/types";
import { cn } from "@/lib/utils";

const HREF: Record<string, string> = {
  foundations: "/courses/foundations",
  "saudi-spoken": "/saudi",
  "madinah-companion": "/madinah",
  "bayna-yadayk-companion": "/bayna-yadayk",
};

const WHY: Record<string, string> = {
  foundations: "আরবি অক্ষর চিনুন, হরকত পড়ুন আর কঠিন আওয়াজগুলো ঠিকভাবে বলতে শিখুন। সবকিছুর ভিত্তি এটাই।",
  "saudi-spoken": "দোকান, ট্যাক্সি ও কাজে প্রতিদিন যে কথাগুলো লাগে — প্রথম সপ্তাহ থেকেই ব্যবহার করুন।",
  "madinah-companion": "ধাপে ধাপে ব্যাকরণ: এটা/ওটা, সর্বনাম, বাক্য গঠন, ক্রিয়া। আরবি পড়া ও বোঝার ভিত্তি।",
  "bayna-yadayk-companion": "পরিবার, কাজ, বাজার, খাবার — বিষয়ভিত্তিক কথোপকথনে শোনা ও বলার দক্ষতা।",
};

const DAILY = [
  ["১০ মিনিট", "শব্দভান্ডার", "আজকের ৫টি শব্দ ও রিভিশন"],
  ["১০ মিনিট", "ব্যাকরণ", "মদিনা কোর্সের একটি পাঠ"],
  ["১০ মিনিট", "শোনা", "শোনার অনুশীলন বা ভিডিও"],
  ["১০ মিনিট", "বলা", "সৌদি বাক্য জোরে বলা ও AI শিক্ষক"],
  ["৫ মিনিট", "রিভিশন", "সংরক্ষিত শব্দ রিভিশন"],
  ["৫ মিনিট", "লেখা", "আরবি টাইপিং পাঠ বা টেস্ট"],
];

export default function StartPage() {
  const { data, error, isLoading, mutate } = useApi<Course[]>("courses/");
  if (isLoading) return <LoadingState rows={4} />;
  if (error || !data) return <ErrorState error={error} onRetry={() => mutate()} />;

  const firstUnfinished = data.find((c) => c.completed_count < c.lesson_count);

  return (
    <div className="space-y-6">
      <PageHeader titleAr="هَيَّا نَبْدَأ" title="শেখা শুরু করুন" description="এই ক্রমে এগোলে সবচেয়ে সহজ হবে। প্রতিটি ধাপ শেষ করে পরেরটিতে যান — তবে সৌদি কথ্য আরবি শুরু থেকেই পাশাপাশি চালাতে পারেন।" />

      <ol className="space-y-3">
        {data.map((c, i) => {
          const pct = c.lesson_count ? Math.round((c.completed_count / c.lesson_count) * 100) : 0;
          const current = c.id === firstUnfinished?.id;
          return (
            <li key={c.id}>
              <Card className={cn(current && "ring-2 ring-emerald")}>
                <CardContent className="flex flex-col gap-3 sm:flex-row sm:items-center">
                  <span className={cn("flex size-12 shrink-0 items-center justify-center rounded-full text-xl font-bold", pct === 100 ? "bg-emerald text-emerald-foreground" : "bg-muted")}>
                    {pct === 100 ? <CheckCircle2 /> : bnNum(i + 1)}
                  </span>
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-baseline gap-2">
                      <h2 className="text-lg font-bold">{c.title_bn}</h2>
                      {c.title_ar && <span dir="rtl" lang="ar" className="arabic text-emerald">{c.title_ar}</span>}
                    </div>
                    <p className="text-sm text-muted-foreground">{WHY[c.slug] ?? c.description_bn}</p>
                    <div className="flex items-center gap-2">
                      <Progress value={pct} className="max-w-xs flex-1" aria-label={`${c.title_bn} অগ্রগতি`} />
                      <span className="text-xs text-muted-foreground">{bnNum(c.completed_count)}/{bnNum(c.lesson_count)}</span>
                    </div>
                  </div>
                  <Link href={HREF[c.slug] ?? `/courses/${c.slug}`} className={cn(buttonVariants({ variant: current ? "default" : "outline" }), current && "bg-emerald text-emerald-foreground hover:bg-emerald/90")}>
                    {pct === 0 ? "শুরু করুন" : pct === 100 ? "রিভিশন" : "চালিয়ে যান"} <ArrowLeft className="rotate-180" />
                  </Link>
                </CardContent>
              </Card>
            </li>
          );
        })}
      </ol>

      <Card>
        <CardContent className="space-y-3">
          <h2 className="text-lg font-bold">প্রতিদিনের ৫০ মিনিটের রুটিন</h2>
          <div className="grid gap-2 sm:grid-cols-3 lg:grid-cols-6">
            {DAILY.map(([min, title, desc]) => (
              <div key={title} className="rounded-lg bg-muted/60 p-3">
                <p className="text-sm font-bold text-emerald">{min}</p>
                <p className="font-semibold">{title}</p>
                <p className="text-xs text-muted-foreground">{desc}</p>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
