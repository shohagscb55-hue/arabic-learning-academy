"use client";

import { CheckCircle2, ExternalLink, Heart, Trash2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { AudioButton } from "@/components/audio-button";
import { NotesPanel } from "@/components/notes-panel";
import { ErrorState, LoadingState } from "@/components/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { del, errorMessage, patch, post, useApi } from "@/lib/api";
import type { Video } from "@/lib/types";

type Word = { arabic: string; plain: string; known: { id: number; meaning_bn: string; pronunciation_bn: string } | null; saved: boolean };
type VideoWord = { id: number; arabic: string; pronunciation_bn: string; meaning_bn: string };

function TranscriptTools({ video, onChange }: { video: Video; onChange: () => void }) {
  const [text, setText] = useState(video.transcript);
  const { data: words, mutate: refreshWords } = useApi<{ count: number; words: Word[] }>(video.transcript ? `videos/library/${video.id}/transcript_words/` : null);
  const { data: myWords, mutate: refreshMine } = useApi<VideoWord[]>(`videos/words/?video=${video.id}`);
  const [meaning, setMeaning] = useState<Record<string, string>>({});

  async function saveTranscript() {
    try {
      await patch(`videos/library/${video.id}/`, { transcript: text });
      toast.success("ট্রান্সক্রিপ্ট সংরক্ষিত হয়েছে।");
      onChange();
      void refreshWords();
    } catch (e) {
      toast.error(errorMessage(e));
    }
  }

  async function addWord(w: Word) {
    try {
      await post("videos/words/", { video: video.id, arabic: w.arabic, meaning_bn: meaning[w.arabic] ?? w.known?.meaning_bn ?? "", pronunciation_bn: w.known?.pronunciation_bn ?? "" });
      void refreshWords();
      void refreshMine();
    } catch (e) {
      toast.error(errorMessage(e));
    }
  }

  return (
    <Card>
      <CardHeader><CardTitle className="text-lg">ট্রান্সক্রিপ্ট থেকে শব্দ তালিকা</CardTitle></CardHeader>
      <CardContent className="space-y-3">
        {video.is_own ? (
          <>
            <p className="text-sm text-muted-foreground">ভিডিওর আরবি লেখা (সাবটাইটেল) নিজে কপি/টাইপ করে এখানে দিন। এরপর অ্যাপ শব্দগুলো আলাদা করে দেখাবে।</p>
            <Textarea dir="rtl" lang="ar" value={text} onChange={(e) => setText(e.target.value)} rows={5} className="arabic text-lg" />
            <Button size="sm" onClick={saveTranscript}>ট্রান্সক্রিপ্ট সংরক্ষণ</Button>
          </>
        ) : !video.transcript && <p className="text-sm text-muted-foreground">এই ভিডিওর ট্রান্সক্রিপ্ট নেই।</p>}
        {words && words.words.length > 0 && (
          <div className="max-h-96 divide-y overflow-y-auto rounded-lg border">
            {words.words.map((w) => (
              <div key={w.plain} className="flex flex-wrap items-center gap-2 p-2">
                <AudioButton text={w.arabic} size="icon-sm" />
                <span dir="rtl" lang="ar" className="arabic w-28 text-xl">{w.arabic}</span>
                {w.known ? (
                  <span className="flex-1 text-sm">{w.known.meaning_bn} <span className="text-muted-foreground">({w.known.pronunciation_bn})</span></span>
                ) : (
                  <Input className="h-8 flex-1" placeholder="বাংলা অর্থ লিখুন" value={meaning[w.arabic] ?? ""} onChange={(e) => setMeaning((m) => ({ ...m, [w.arabic]: e.target.value }))} />
                )}
                <Button size="xs" variant={w.saved ? "ghost" : "outline"} disabled={w.saved} onClick={() => addWord(w)}>
                  {w.saved ? "✓ তালিকায়" : "যোগ করুন"}
                </Button>
              </div>
            ))}
          </div>
        )}
        {myWords && myWords.length > 0 && (
          <div>
            <p className="mb-1 font-semibold">আমার শব্দ তালিকা ({myWords.length})</p>
            <div className="flex flex-wrap gap-2">
              {myWords.map((w) => (
                <span key={w.id} className="flex items-center gap-1 rounded-full border bg-card px-3 py-1 text-sm">
                  <span dir="rtl" lang="ar" className="arabic text-base">{w.arabic}</span> — {w.meaning_bn || "?"}
                  <button aria-label="মুছুন" onClick={async () => { await del(`videos/words/${w.id}/`); void refreshMine(); void refreshWords(); }}>
                    <Trash2 className="size-3" />
                  </button>
                </span>
              ))}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export function VideoView({ id }: { id: string }) {
  const router = useRouter();
  const { data: v, error, isLoading, mutate } = useApi<Video>(`videos/library/${id}/`);
  if (isLoading) return <LoadingState rows={3} />;
  if (error || !v) return <ErrorState error={error} onRetry={() => mutate()} />;

  async function progress(body: Partial<Pick<Video, "watched" | "favorite">>) {
    await post(`videos/library/${v!.id}/progress/`, body);
    if (body.watched) void post("progress/activity/", { category: "listening", minutes: 10 }).catch(() => undefined);
    void mutate();
  }

  return (
    <div className="space-y-5">
      <Link href="/youtube" className="text-sm text-muted-foreground hover:underline">← ইউটিউব শিক্ষা</Link>
      <div className="aspect-video w-full overflow-hidden rounded-xl bg-black">
        <iframe
          className="size-full"
          src={`https://www.youtube-nocookie.com/embed/${v.youtube_id}?rel=0`}
          title={v.title}
          allow="accelerometer; encrypted-media; gyroscope; picture-in-picture"
          allowFullScreen
          referrerPolicy="strict-origin-when-cross-origin"
        />
      </div>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 dir="auto" className="text-xl font-bold">{v.title}</h1>
          <p className="text-muted-foreground">{v.channel}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant={v.watched ? "secondary" : "default"} onClick={() => progress({ watched: !v.watched })}>
            <CheckCircle2 /> {v.watched ? "দেখা হয়েছে" : "দেখা শেষ"}
          </Button>
          <Button variant="outline" onClick={() => progress({ favorite: !v.favorite })} aria-label="প্রিয়">
            <Heart className={v.favorite ? "fill-rose-500 text-rose-500" : ""} />
          </Button>
          <a href={v.url} target="_blank" rel="noopener noreferrer"><Button variant="ghost"><ExternalLink /> YouTube</Button></a>
          {v.is_own && (
            <Button variant="ghost" onClick={async () => { await del(`videos/library/${v.id}/`); router.push("/youtube"); }} aria-label="মুছুন"><Trash2 /></Button>
          )}
        </div>
      </div>
      {v.notes_bn && <Card size="sm"><CardContent className="whitespace-pre-line">{v.notes_bn}</CardContent></Card>}
      <div className="grid gap-4 lg:grid-cols-2">
        <TranscriptTools video={v} onChange={() => mutate()} />
        <NotesPanel video={v.id} />
      </div>
    </div>
  );
}
