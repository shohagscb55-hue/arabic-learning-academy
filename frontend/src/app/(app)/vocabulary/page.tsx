"use client";

import { Check, Eye, Search, Trash2, X } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { AudioButton } from "@/components/audio-button";
import { VocabCard } from "@/components/cards";
import { EmptyState, ErrorState, LoadingState, PageHeader } from "@/components/states";
import { ArabicText, BengaliText } from "@/components/text";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { del, post, useApi, type Paginated } from "@/lib/api";
import { bnNum, LEVEL_BN, topicBn } from "@/lib/labels";
import type { SavedWord, Vocabulary } from "@/lib/types";

function Browse() {
  const [q, setQ] = useState("");
  const [level, setLevel] = useState("");
  const [page, setPage] = useState(1);
  const params = new URLSearchParams({ page: String(page), page_size: "30" });
  if (q.trim()) params.set("search", q.trim());
  if (level) params.set("level", level);
  const { data, error, isLoading, mutate } = useApi<Paginated<Vocabulary>>(`curriculum/vocabulary/?${params}`);
  const words = data?.results.filter((w) => w.part_of_speech !== "letter") ?? [];

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1">
          <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} placeholder="বাংলা বা আরবিতে খুঁজুন" className="h-11 pl-9" dir="auto" />
        </div>
        <select value={level} onChange={(e) => { setLevel(e.target.value); setPage(1); }} className="h-11 rounded-lg border bg-background px-3" aria-label="স্তর">
          <option value="">সব স্তর</option>
          {Object.entries(LEVEL_BN).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </div>
      {isLoading ? <LoadingState /> : error ? <ErrorState error={error} onRetry={() => mutate()} /> : words.length === 0 ? (
        <EmptyState title="কোনো শব্দ পাওয়া যায়নি।" />
      ) : (
        <>
          <p className="text-sm text-muted-foreground">মোট {bnNum(data!.count)}টি শব্দ</p>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{words.map((w) => <VocabCard key={w.id} word={w} />)}</div>
          <div className="flex justify-center gap-2">
            <Button variant="outline" disabled={!data?.previous} onClick={() => setPage((p) => p - 1)}>আগের</Button>
            <Button variant="outline" disabled={!data?.next} onClick={() => setPage((p) => p + 1)}>পরের</Button>
          </div>
        </>
      )}
    </div>
  );
}

function Saved() {
  const { data, error, isLoading, mutate } = useApi<Paginated<SavedWord>>("progress/saved-words/?page_size=200");
  if (isLoading) return <LoadingState />;
  if (error) return <ErrorState error={error} onRetry={() => mutate()} />;
  if (!data?.results.length) return <EmptyState title="এখনো কোনো শব্দ সংরক্ষণ করেননি।">শব্দের পাশে 🔖 চাপলে এখানে আসবে।</EmptyState>;
  return (
    <div className="divide-y rounded-xl border bg-card">
      {data.results.map((s) => (
        <div key={s.id} className="flex items-center gap-3 p-3">
          <AudioButton text={s.vocabulary_detail.arabic} audio={s.vocabulary_detail.audio} size="icon-sm" />
          <div className="min-w-0 flex-1">
            <p className="font-semibold">{s.vocabulary_detail.meaning_bn}</p>
            <p className="text-xs text-muted-foreground">
              {s.vocabulary_detail.pronunciation_bn} · বক্স {bnNum(s.box)}/৫ {s.is_mastered && "· ✅ আয়ত্তে"}
            </p>
          </div>
          <ArabicText size="md">{s.vocabulary_detail.arabic}</ArabicText>
          <Button variant="ghost" size="icon-sm" aria-label="মুছুন" onClick={async () => { await del(`progress/saved-words/${s.id}/`); void mutate(); }}>
            <Trash2 />
          </Button>
        </div>
      ))}
    </div>
  );
}

function Review() {
  const { data, error, isLoading, mutate } = useApi<SavedWord[]>("progress/saved-words/due/");
  const [i, setI] = useState(0);
  const [shown, setShown] = useState(false);
  const [stats, setStats] = useState({ right: 0, wrong: 0 });

  if (isLoading) return <LoadingState rows={1} />;
  if (error) return <ErrorState error={error} onRetry={() => mutate()} />;
  const cards = data ?? [];
  if (cards.length === 0 || i >= cards.length) {
    return (
      <EmptyState title={i > 0 ? `রিভিশন শেষ! ✅ ${bnNum(stats.right)}টি মনে ছিল, ${bnNum(stats.wrong)}টি আবার দেখতে হবে।` : "আজ রিভিশনের কোনো শব্দ বাকি নেই। 🎉"}>
        {i > 0 && <Button variant="outline" onClick={() => { setI(0); setStats({ right: 0, wrong: 0 }); void mutate(); }}>আবার দেখুন</Button>}
      </EmptyState>
    );
  }
  const w = cards[i].vocabulary_detail;

  async function answer(correct: boolean) {
    await post(`progress/saved-words/${cards[i].id}/review/`, { correct });
    setStats((s) => (correct ? { ...s, right: s.right + 1 } : { ...s, wrong: s.wrong + 1 }));
    setShown(false);
    setI((x) => x + 1);
  }

  return (
    <Card className="mx-auto max-w-lg">
      <CardContent className="space-y-5 py-6 text-center">
        <p className="text-sm text-muted-foreground">{bnNum(i + 1)}/{bnNum(cards.length)} · আরবি শব্দটি দেখে অর্থ মনে করুন</p>
        <div className="flex items-center justify-center gap-3">
          <AudioButton text={w.arabic} audio={w.audio} />
          <ArabicText size="xl">{w.arabic}</ArabicText>
        </div>
        {shown ? (
          <div className="space-y-1">
            <BengaliText className="text-muted-foreground">উচ্চারণ: {w.pronunciation_bn}</BengaliText>
            <BengaliText className="text-2xl font-bold">{w.meaning_bn}</BengaliText>
            {w.topic && <p className="text-xs text-muted-foreground">{topicBn(w.topic)}</p>}
          </div>
        ) : (
          <Button variant="outline" size="lg" onClick={() => setShown(true)}><Eye /> অর্থ দেখুন</Button>
        )}
        {shown && (
          <div className="grid grid-cols-2 gap-2">
            <Button size="lg" variant="outline" className="border-destructive/40 text-destructive" onClick={() => answer(false)}><X /> মনে ছিল না</Button>
            <Button size="lg" className="bg-emerald text-emerald-foreground hover:bg-emerald/90" onClick={() => answer(true)}><Check /> মনে ছিল</Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function VocabularyTabs() {
  const tab = useSearchParams().get("tab") ?? "browse";
  return (
    <Tabs defaultValue={tab} className="gap-4">
      <TabsList className="h-10">
        <TabsTrigger value="browse" className="px-4">সব শব্দ</TabsTrigger>
        <TabsTrigger value="saved" className="px-4">সংরক্ষিত</TabsTrigger>
        <TabsTrigger value="review" className="px-4">রিভিশন</TabsTrigger>
      </TabsList>
      <TabsContent value="browse"><Browse /></TabsContent>
      <TabsContent value="saved"><Saved /></TabsContent>
      <TabsContent value="review"><Review /></TabsContent>
    </Tabs>
  );
}

export default function VocabularyPage() {
  return (
    <div>
      <PageHeader titleAr="المُفْرَدَات" title="শব্দভান্ডার" description="শব্দ খুঁজুন, সংরক্ষণ করুন এবং নির্দিষ্ট বিরতিতে রিভিশন করুন — যাতে ভুলে না যান।" />
      <Suspense fallback={<LoadingState />}>
        <VocabularyTabs />
      </Suspense>
    </div>
  );
}
