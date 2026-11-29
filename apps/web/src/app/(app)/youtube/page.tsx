"use client";

import { CheckCircle2, Heart, Plus, Search } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";

import { EmptyState, ErrorState, LoadingState, PageHeader } from "@/components/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, api, errorMessage, post, useApi, type Paginated } from "@/lib/api";
import { LEVEL_BN } from "@/lib/labels";
import type { Video } from "@/lib/types";
import { cn } from "@/lib/utils";

const CATEGORIES: [string, string][] = [
  ["madinah", "মদিনা আরবি"], ["bayna_yadayk", "বাইনা ইয়াদাইক"], ["saudi", "সৌদি কথ্য"],
  ["pronunciation", "উচ্চারণ"], ["conversation", "কথোপকথন"], ["other", "অন্যান্য"],
];
const SUGGESTED = ["Madinah Arabic Book 1 lesson 1", "Al Arabiyyah Bayna Yadayk lesson 1", "Saudi Arabic dialect phrases", "Arabic pronunciation makharij", "تعلم اللهجة السعودية"];

type SearchItem = { youtube_id: string; title: string; channel: string; thumbnail_url: string; description: string };

function AddVideoDialog({ open, onOpenChange, initial, onSaved }: { open: boolean; onOpenChange: (o: boolean) => void; initial?: Partial<SearchItem>; onSaved: () => void }) {
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.currentTarget).entries());
    setBusy(true);
    try {
      await post("videos/library/", { ...f, thumbnail_url: initial?.thumbnail_url ?? "" });
      toast.success("ভিডিও যোগ হয়েছে।");
      onOpenChange(false);
      onSaved();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader><DialogTitle>ভিডিও যোগ করুন</DialogTitle></DialogHeader>
        <form onSubmit={submit} className="space-y-3">
          <div className="space-y-1.5"><Label htmlFor="video_url">YouTube লিংক</Label>
            <Input id="video_url" name="video_url" required defaultValue={initial?.youtube_id ? `https://www.youtube.com/watch?v=${initial.youtube_id}` : ""} placeholder="https://youtu.be/..." /></div>
          <div className="space-y-1.5"><Label htmlFor="title">শিরোনাম</Label><Input id="title" name="title" required defaultValue={initial?.title} /></div>
          <div className="space-y-1.5"><Label htmlFor="channel">চ্যানেল</Label><Input id="channel" name="channel" required defaultValue={initial?.channel} /></div>
          <div className="grid grid-cols-2 gap-2">
            <div className="space-y-1.5"><Label htmlFor="level">স্তর</Label>
              <select id="level" name="level" className="h-9 w-full rounded-lg border bg-background px-2">
                {Object.entries(LEVEL_BN).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select></div>
            <div className="space-y-1.5"><Label htmlFor="category">বিষয়</Label>
              <select id="category" name="category" className="h-9 w-full rounded-lg border bg-background px-2">
                {CATEGORIES.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select></div>
          </div>
          <div className="space-y-1.5"><Label htmlFor="topic">টপিক</Label><Input id="topic" name="topic" placeholder="যেমন: অভিবাদন, পাঠ ৩" /></div>
          <div className="space-y-1.5"><Label htmlFor="notes_bn">বাংলা নোট</Label><Textarea id="notes_bn" name="notes_bn" rows={3} /></div>
          <Button type="submit" disabled={busy} className="w-full">সংরক্ষণ করুন</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function VideoGrid({ videos }: { videos: Video[] }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {videos.map((v) => (
        <Link key={v.id} href={`/youtube/${v.id}`}>
          <Card className="h-full overflow-hidden pt-0 transition-shadow hover:shadow-md">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={v.thumbnail_url || `https://i.ytimg.com/vi/${v.youtube_id}/mqdefault.jpg`} alt="" className="aspect-video w-full object-cover" loading="lazy" />
            <CardContent className="space-y-1">
              <p dir="auto" className="line-clamp-2 font-semibold">{v.title}</p>
              <p className="text-sm text-muted-foreground">{v.channel}</p>
              <div className="flex flex-wrap items-center gap-1.5 text-xs">
                <span className="rounded bg-muted px-1.5 py-0.5">{LEVEL_BN[v.level]}</span>
                <span className="rounded bg-muted px-1.5 py-0.5">{CATEGORIES.find(([k]) => k === v.category)?.[1]}</span>
                {v.watched && <span className="flex items-center gap-0.5 text-emerald"><CheckCircle2 className="size-3" /> দেখা হয়েছে</span>}
                {v.favorite && <Heart className="size-3 fill-rose-500 text-rose-500" />}
              </div>
            </CardContent>
          </Card>
        </Link>
      ))}
    </div>
  );
}

function Library({ onAdd }: { onAdd: () => void }) {
  const [filter, setFilter] = useState("");
  const [category, setCategory] = useState("");
  const [level, setLevel] = useState("");
  const params = new URLSearchParams({ page_size: "60" });
  if (filter) params.set("filter", filter);
  if (category) params.set("category", category);
  if (level) params.set("level", level);
  const { data, error, isLoading, mutate } = useApi<Paginated<Video>>(`videos/library/?${params}`);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {[["", "সব"], ["favorites", "❤️ প্রিয়"], ["watched", "✅ দেখা"], ["unwatched", "নতুন"]].map(([k, v]) => (
          <Button key={k} size="sm" variant={filter === k ? "default" : "outline"} onClick={() => setFilter(k)}>{v}</Button>
        ))}
        <select value={category} onChange={(e) => setCategory(e.target.value)} className="h-7 rounded-lg border bg-background px-2 text-sm" aria-label="বিষয়">
          <option value="">সব বিষয়</option>
          {CATEGORIES.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <select value={level} onChange={(e) => setLevel(e.target.value)} className="h-7 rounded-lg border bg-background px-2 text-sm" aria-label="স্তর">
          <option value="">সব স্তর</option>
          {Object.entries(LEVEL_BN).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </div>
      {isLoading ? <LoadingState /> : error ? <ErrorState error={error} onRetry={() => mutate()} /> : !data?.results.length ? (
        <EmptyState title="লাইব্রেরিতে এখনো ভিডিও নেই।">
          <Button onClick={onAdd}><Plus /> প্রথম ভিডিও যোগ করুন</Button>
        </EmptyState>
      ) : <VideoGrid videos={data.results} />}
    </div>
  );
}

function YouTubeSearch({ onPick }: { onPick: (i: SearchItem) => void }) {
  const [q, setQ] = useState("");
  const [items, setItems] = useState<SearchItem[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run(query: string) {
    if (!query.trim()) return;
    setQ(query);
    setBusy(true);
    setErr(null);
    try {
      const r = await api<{ items: SearchItem[] }>(`videos/youtube-search/?q=${encodeURIComponent(query)}`);
      setItems(r.items);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : errorMessage(e));
      setItems(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <form onSubmit={(e) => { e.preventDefault(); void run(q); }} className="flex gap-2">
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="YouTube-এ খুঁজুন" className="h-11" dir="auto" />
        <Button type="submit" disabled={busy} className="h-11"><Search /> খুঁজুন</Button>
      </form>
      <div className="flex flex-wrap gap-1.5">
        {SUGGESTED.map((s) => (
          <button key={s} onClick={() => run(s)} className="rounded-full border bg-card px-3 py-1 text-sm hover:bg-muted" dir="auto">{s}</button>
        ))}
      </div>
      {err && <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900 dark:bg-amber-950/40 dark:text-amber-200">{err}</p>}
      {busy && <LoadingState />}
      {items && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((i) => (
            <Card key={i.youtube_id} className="overflow-hidden pt-0">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={i.thumbnail_url} alt="" className="aspect-video w-full object-cover" loading="lazy" />
              <CardContent className="space-y-2">
                <p dir="auto" className="line-clamp-2 font-semibold">{i.title}</p>
                <p className="text-sm text-muted-foreground">{i.channel}</p>
                <Button size="sm" onClick={() => onPick(i)}><Plus /> লাইব্রেরিতে যোগ করুন</Button>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

export default function YouTubePage() {
  const [dialog, setDialog] = useState<{ open: boolean; initial?: Partial<SearchItem> }>({ open: false });
  const [version, setVersion] = useState(0);
  return (
    <div>
      <PageHeader titleAr="التَّعَلُّم بِالفِيدْيُو" title="ইউটিউব শিক্ষা" description="আরবি শেখার ভিডিও খুঁজুন, স্তর ও বিষয় অনুযায়ী সাজান, দেখা ভিডিও ট্র্যাক করুন এবং বাংলায় নোট রাখুন।"
        actions={<Button onClick={() => setDialog({ open: true })}><Plus /> লিংক দিয়ে যোগ করুন</Button>} />
      <Tabs defaultValue="library" className="gap-4">
        <TabsList className="h-10">
          <TabsTrigger value="library" className="px-4">আমার লাইব্রেরি</TabsTrigger>
          <TabsTrigger value="search" className="px-4">YouTube সার্চ</TabsTrigger>
        </TabsList>
        <TabsContent value="library"><Library key={version} onAdd={() => setDialog({ open: true })} /></TabsContent>
        <TabsContent value="search"><YouTubeSearch onPick={(i) => setDialog({ open: true, initial: i })} /></TabsContent>
      </Tabs>
      {dialog.open && (
        <AddVideoDialog open={dialog.open} initial={dialog.initial} onOpenChange={(o) => setDialog((d) => ({ ...d, open: o }))} onSaved={() => setVersion((v) => v + 1)} />
      )}
      <p className={cn("mt-6 text-xs text-muted-foreground")}>ভিডিওগুলো YouTube-এর অফিসিয়াল প্লেয়ারে চলে। কোনো ভিডিও ডাউনলোড বা কপি করা হয় না।</p>
    </div>
  );
}
