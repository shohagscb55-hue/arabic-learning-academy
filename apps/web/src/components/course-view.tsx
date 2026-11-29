"use client";

import { CheckCircle2, Circle, CircleDot, Info, Plus } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";

import { ErrorState, LoadingState, PageHeader } from "@/components/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage, post, useApi } from "@/lib/api";
import { bnNum, STATUS_BN } from "@/lib/labels";
import type { Book, Chapter, Course, LessonStatus, LessonSummary, TocEntry } from "@/lib/types";
import { cn } from "@/lib/utils";

function StatusIcon({ status }: { status: LessonStatus }) {
  if (status === "completed") return <CheckCircle2 className="size-5 shrink-0 text-emerald" aria-label={STATUS_BN.completed} />;
  if (status === "in_progress") return <CircleDot className="size-5 shrink-0 text-amber-500" aria-label={STATUS_BN.in_progress} />;
  return <Circle className="size-5 shrink-0 text-muted-foreground/50" aria-label={STATUS_BN.not_started} />;
}

function AddReferenceDialog({ chapter, book, open, onOpenChange, onCreated }: {
  chapter: Chapter; book?: Book; open: boolean; onOpenChange: (o: boolean) => void; onCreated: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [tocId, setTocId] = useState("");
  // Only tables of contents an admin checked against the printed edition are offered.
  const { data: toc } = useApi<TocEntry[]>(open && book ? `books/toc/?volume__book=${book.id}&verified=true` : null);
  const volumeTitle = (id: number) => book?.volumes.find((v) => v.id === id)?.title_bn ?? "";
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.currentTarget).entries()) as Record<string, string>;
    setBusy(true);
    try {
      await post("lessons/", {
        chapter: chapter.id,
        ...(tocId
          ? { toc_entry: Number(tocId), title_bn: f.title_bn || undefined, source_reference: f.source_reference || undefined }
          : {
              title_bn: f.title_bn,
              source_reference: f.source_reference,
              book_volume: f.book_volume ? Number(f.book_volume) : null,
            }),
        explanation_bn: f.explanation_bn || "এই পাঠের নোট এখানে লিখুন।",
        skill: "grammar",
      });
      setTocId("");
      toast.success("আপনার পাঠ যোগ হয়েছে।");
      onOpenChange(false);
      onCreated();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>নিজের বইয়ের পাঠ যোগ করুন</DialogTitle>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-3">
          {toc && toc.length > 0 && (
            <div className="space-y-1.5">
              <Label htmlFor="toc_entry">বইয়ের সূচিপত্র থেকে পাঠ</Label>
              <select id="toc_entry" value={tocId} onChange={(e) => setTocId(e.target.value)}
                      className="h-9 w-full rounded-lg border bg-background px-2">
                <option value="">— নিজে লিখব —</option>
                {toc.map((t) => (
                  <option key={t.id} value={t.id}>
                    {volumeTitle(t.volume)} · পাঠ {bnNum(t.number)}: {t.title_bn || t.title_ar}
                  </option>
                ))}
              </select>
              <p className="text-xs text-muted-foreground">সূচিপত্রটি ছাপা বইয়ের সাথে মিলিয়ে যাচাই করা। বেছে নিলে নাম ও পৃষ্ঠা নিজে থেকে বসবে।</p>
            </div>
          )}
          <div className="space-y-1.5">
            <Label htmlFor="title_bn">পাঠের নাম{tocId && " (ঐচ্ছিক)"}</Label>
            <Input id="title_bn" name="title_bn" required={!tocId} placeholder="যেমন: হাযা — এটা" />
          </div>
          {!tocId && book && book.volumes.length > 0 && (
            <div className="space-y-1.5">
              <Label htmlFor="book_volume">খণ্ড</Label>
              <select id="book_volume" name="book_volume" className="h-9 w-full rounded-lg border bg-background px-2">
                <option value="">— বেছে নিন —</option>
                {book.volumes.map((v) => (
                  <option key={v.id} value={v.id}>{v.title_bn}</option>
                ))}
              </select>
            </div>
          )}
          <div className="space-y-1.5">
            <Label htmlFor="source_reference">বইয়ের রেফারেন্স</Label>
            <Input id="source_reference" name="source_reference" required={!tocId} placeholder={tocId ? "সূচিপত্র থেকে নেওয়া হবে" : "যেমন: বই ১, পাঠ ৩, পৃষ্ঠা ১২"} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="explanation_bn">আপনার নোট (ঐচ্ছিক)</Label>
            <Textarea id="explanation_bn" name="explanation_bn" rows={4} placeholder="শিক্ষকের ব্যাখ্যা বা নিজের নোট লিখুন" />
          </div>
          <p className="text-xs text-muted-foreground">বইয়ের পাতার ছবি পাঠ খোলার পর আপলোড করতে পারবেন। এগুলো শুধু আপনি দেখবেন।</p>
          <Button type="submit" disabled={busy} className="w-full">যোগ করুন</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function LessonList({ lessons, emptyText }: { lessons: LessonSummary[]; emptyText: string }) {
  if (lessons.length === 0) return <p className="text-sm text-muted-foreground">{emptyText}</p>;
  return (
    <ol className="divide-y">
      {lessons.map((l, i) => (
        <li key={l.id}>
          <Link href={`/lessons/${l.id}`} className="flex items-center gap-3 py-3 hover:bg-muted/50 sm:px-2">
            <StatusIcon status={l.status} />
            <span className="w-6 text-sm text-muted-foreground">{bnNum(i + 1)}</span>
            <span className="min-w-0 flex-1">
              <span className="block font-medium">{l.title || l.title_bn}</span>
              {l.source_reference && <span className="block text-xs text-muted-foreground">📖 {l.source_reference}</span>}
            </span>
            {l.title_ar && <span dir="rtl" lang="ar" className="arabic hidden text-lg text-muted-foreground sm:block">{l.title_ar}</span>}
            <span className={cn("text-xs", l.status === "completed" ? "text-emerald" : "text-muted-foreground")}>{bnNum(l.estimated_minutes)} মি.</span>
          </Link>
        </li>
      ))}
    </ol>
  );
}

export function CourseView({ slug, titleAr, intro, children }: { slug: string; titleAr?: string; intro?: React.ReactNode; children?: React.ReactNode }) {
  const { data: course, error, isLoading, mutate } = useApi<Course>(`courses/${slug}/`);
  const { data: books } = useApi<Book[]>(course?.book ? "books/" : null);
  const courseBook = books?.find((b) => b.id === course?.book);
  const [addTo, setAddTo] = useState<Chapter | null>(null);

  if (isLoading) return <LoadingState rows={5} />;
  if (error || !course) return <ErrorState error={error} onRetry={() => mutate()} />;

  const textbook = course.track === "madinah" || course.track === "bayna_yadayk";
  const percent = course.lesson_count ? Math.round((course.completed_count / course.lesson_count) * 100) : 0;

  return (
    <div className="space-y-6">
      <PageHeader title={course.title_bn} titleAr={titleAr ?? course.title_ar} description={course.description_bn} />
      <Card size="sm">
        <CardContent className="space-y-2">
          <div className="flex justify-between text-sm">
            <span>{bnNum(course.completed_count)}/{bnNum(course.lesson_count)} পাঠ সম্পন্ন</span>
            <span className="font-semibold">{bnNum(percent)}%</span>
          </div>
          <Progress value={percent} aria-label="কোর্সের অগ্রগতি" />
        </CardContent>
      </Card>

      {intro}

      {textbook && courseBook && (
        <Card className="border-emerald/30 bg-accent/40">
          <CardContent className="space-y-2 text-sm">
            <p className="flex items-center gap-2 font-semibold"><Info className="size-4" /> {courseBook.title_bn} — {courseBook.authors}</p>
            <p className="text-muted-foreground">{courseBook.copyright_note_bn}</p>
          </CardContent>
        </Card>
      )}

      {children}

      {course.units?.map((u) => {
        const isMine = u.slug === "my-textbook-lessons";
        // A unit with a single chapter of the same name shows its lessons directly (no duplicate heading).
        const flat = u.chapters.length === 1 && u.chapters[0].slug === u.slug;
        return (
          <Card key={u.id}>
            <CardHeader className="flex flex-row items-start justify-between gap-2">
              <div>
                {u.title_ar && <p dir="rtl" lang="ar" className="arabic text-lg text-emerald">{u.title_ar}</p>}
                <CardTitle className="text-lg">{u.title_bn}</CardTitle>
                {u.description_bn && <p className="mt-1 text-sm text-muted-foreground">{u.description_bn}</p>}
              </div>
              {isMine && textbook && u.chapters[0] && (
                <Button size="sm" onClick={() => setAddTo(u.chapters[0])}><Plus /> পাঠ যোগ করুন</Button>
              )}
            </CardHeader>
            <CardContent className="space-y-4">
              {u.chapters.map((ch) => (
                <div key={ch.id}>
                  {!flat && (
                    <p className="mb-1 flex items-center gap-2 text-sm font-semibold text-muted-foreground">
                      {ch.title_bn}
                      {ch.textbook_verified && <span className="rounded bg-accent px-1.5 text-xs text-accent-foreground">বইয়ের সাথে মেলানো</span>}
                    </p>
                  )}
                  <LessonList lessons={ch.lessons} emptyText={isMine ? "এখনো কোনো পাঠ যোগ করা হয়নি।" : "শীঘ্রই আসছে।"} />
                </div>
              ))}
            </CardContent>
          </Card>
        );
      })}
      {addTo && (
        <AddReferenceDialog chapter={addTo} book={courseBook} open={!!addTo} onOpenChange={(o) => !o && setAddTo(null)} onCreated={() => mutate()} />
      )}
    </div>
  );
}
