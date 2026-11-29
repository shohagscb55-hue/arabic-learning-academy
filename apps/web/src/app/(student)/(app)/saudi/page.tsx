"use client";

import { Search } from "lucide-react";
import { useState } from "react";

import { ExpressionCard, REGION_BN } from "@/components/cards";
import { CourseView } from "@/components/course-view";
import { EmptyState, ErrorState, LoadingState } from "@/components/states";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useApi, type Paginated } from "@/lib/api";
import { topicBn } from "@/lib/labels";
import type { Expression } from "@/lib/types";
import { cn } from "@/lib/utils";

const SITUATIONS = ["greetings", "introduction", "questions", "courtesy", "shopping", "restaurant", "transport", "directions",
  "workplace", "manager", "customer", "colleague", "appointment", "emergency"];

function Phrasebook() {
  const [situation, setSituation] = useState("greetings");
  const [q, setQ] = useState("");
  const [register, setRegister] = useState("");
  const [region, setRegion] = useState("");
  const params = new URLSearchParams({ page_size: "100" });
  if (q.trim()) params.set("search", q.trim());
  else params.set("situation", situation);
  if (register) params.set("register", register);
  if (region) params.set("region", region);
  const { data, error, isLoading, mutate } = useApi<Paginated<Expression>>(`saudi/expressions/?${params}`);
  // Regional forms appear inside their main phrase, unless the learner filters by region.
  const visible = (data?.results ?? []).filter((e) => region || e.variant_of === null);

  return (
    <div className="space-y-4">
      <div className="relative">
        <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="খুঁজুন — বাংলা বা আরবিতে (যেমন: দাম, بكم)" className="h-11 pl-9" dir="auto" />
      </div>
      {!q.trim() && (
        <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="পরিস্থিতি">
          {SITUATIONS.map((s) => (
            <button key={s} role="tab" aria-selected={situation === s} onClick={() => setSituation(s)}
              className={cn("rounded-full border px-3 py-1 text-sm", situation === s ? "border-emerald bg-emerald text-emerald-foreground" : "bg-card hover:bg-muted")}>
              {topicBn(s)}
            </button>
          ))}
        </div>
      )}
      <div className="flex gap-2 text-sm">
        {[["", "সব"], ["saudi", "🟢 শুধু সৌদি কথ্য"], ["both", "⚪ ফুসহা ও সৌদি একই"]].map(([v, label]) => (
          <button key={v} onClick={() => setRegister(v)} className={cn("rounded-lg border px-2.5 py-1", register === v ? "bg-primary text-primary-foreground" : "bg-card")}>
            {label}
          </button>
        ))}
      </div>
      <div className="flex flex-wrap gap-2 text-sm" aria-label="অঞ্চল">
        {[["", "📍 সব অঞ্চল"], ["general", "সারা সৌদি"], ["najdi", REGION_BN.najdi], ["hijazi", REGION_BN.hijazi]].map(([v, label]) => (
          <button key={v} onClick={() => setRegion(v)} aria-pressed={region === v}
            className={cn("rounded-lg border px-2.5 py-1", region === v ? "bg-primary text-primary-foreground" : "bg-card")}>
            {label}
          </button>
        ))}
      </div>
      {isLoading ? <LoadingState /> : error ? <ErrorState error={error} onRetry={() => mutate()} /> : !visible.length ? (
        <EmptyState title="কিছু পাওয়া যায়নি।" />
      ) : (
        <div className="grid gap-3 lg:grid-cols-2">
          {visible.map((e) => <ExpressionCard key={e.id} e={e} />)}
        </div>
      )}
    </div>
  );
}

export default function SaudiPage() {
  return (
    <Tabs defaultValue="phrases" className="gap-4">
      <TabsList className="h-10">
        <TabsTrigger value="phrases" className="px-4">বাক্য সংগ্রহ</TabsTrigger>
        <TabsTrigger value="lessons" className="px-4">পাঠ ও অনুশীলন</TabsTrigger>
      </TabsList>
      <TabsContent value="phrases" className="space-y-4">
        <div>
          <p dir="rtl" lang="ar" className="arabic text-xl text-emerald">اللَّهْجَة السُّعُودِيَّة</p>
          <h1 className="text-2xl font-bold sm:text-3xl">সৌদি কথ্য আরবি</h1>
          <p className="text-muted-foreground">প্রতিটি বাক্যে: আরবি, বাংলা উচ্চারণ, অর্থ, অডিও, বাস্তব উদাহরণ, ফুসহা ও সৌদি রূপ।</p>
        </div>
        <Card size="sm" className="bg-accent/40">
          <CardContent className="text-sm">
            🟢 <b>সৌদি কথ্য</b> = রাস্তায়, দোকানে, কাজে যা শুনবেন। 🔵 <b>ফুসহা</b> = বই, খবর ও অফিসিয়াল ভাষা। দুটোই জানা দরকার।
          </CardContent>
        </Card>
        <Phrasebook />
      </TabsContent>
      <TabsContent value="lessons">
        <CourseView slug="saudi-spoken" />
      </TabsContent>
    </Tabs>
  );
}
