"use client";

import { Gavel, HeartHandshake } from "lucide-react";
import Link from "next/link";

import { ErrorState, LoadingState, PageHeader } from "@/components/states";
import { Card, CardContent } from "@/components/ui/card";
import { useApi } from "@/lib/api";
import type { CulturalTopic } from "@/lib/types";

function TopicGrid({ topics }: { topics: CulturalTopic[] }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {topics.map((t) => (
        <Link key={t.id} href={`/culture/${t.slug}`}>
          <Card className="h-full transition-shadow hover:shadow-md">
            <CardContent className="space-y-1.5">
              {t.title_ar && <p dir="rtl" lang="ar" className="arabic text-lg text-emerald">{t.title_ar}</p>}
              <p className="font-semibold">{t.title_bn}</p>
              <p className="text-xs text-muted-foreground">{t.category_label}</p>
              {t.kind === "legal" && (
                <p className={t.is_verified ? "text-xs text-emerald" : "text-xs text-amber-600 dark:text-amber-400"}>
                  {t.is_verified ? `✓ যাচাই: ${t.source_checked_on}` : "⚠️ সরকারি সূত্রে যাচাই করা হয়নি"}
                </p>
              )}
            </CardContent>
          </Card>
        </Link>
      ))}
    </div>
  );
}

export default function CulturePage() {
  const { data, error, isLoading, mutate } = useApi<CulturalTopic[]>("curriculum/culture/");
  if (isLoading) return <LoadingState rows={4} />;
  if (error || !data) return <ErrorState error={error} onRetry={() => mutate()} />;
  const customs = data.filter((t) => t.kind === "custom");
  const legal = data.filter((t) => t.kind === "legal");
  return (
    <div className="space-y-8">
      <PageHeader titleAr="الثَّقَافَة السُّعُودِيَّة" title="সৌদি সংস্কৃতি" description="সৌদি মানুষের আদব-কায়দা, আতিথেয়তা ও কর্মস্থলের রীতি জানুন। সামাজিক রীতি আর আইনি বাধ্যবাধকতা আলাদা করে দেখানো হয়েছে।" />
      <section className="space-y-3">
        <h2 className="flex items-center gap-2 text-xl font-bold"><HeartHandshake className="text-emerald" /> সামাজিক রীতিনীতি</h2>
        <p className="text-sm text-muted-foreground">এগুলো সাধারণ রীতি ও ভদ্রতা — আইন নয়। অঞ্চল ও পরিবারভেদে ভিন্ন হতে পারে।</p>
        <TopicGrid topics={customs} />
      </section>
      <section className="space-y-3">
        <h2 className="flex items-center gap-2 text-xl font-bold"><Gavel className="text-amber-600" /> আইন ও নিয়মকানুন</h2>
        <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
          আইনি তথ্য পরিবর্তন হতে পারে। প্রতিটি বিষয়ে সরকারি সূত্রের লিংক ও যাচাইয়ের তারিখ দেখানো হয়েছে — সিদ্ধান্ত নেওয়ার আগে সবসময় সরকারি ওয়েবসাইট দেখুন।
        </p>
        <TopicGrid topics={legal} />
      </section>
    </div>
  );
}
