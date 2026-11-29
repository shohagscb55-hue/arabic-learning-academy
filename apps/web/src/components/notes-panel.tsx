"use client";

import { Pin, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { del, errorMessage, patch, post, useApi, type Paginated } from "@/lib/api";
import type { Note } from "@/lib/types";

/** Personal notes attached to a lesson or a video. */
export function NotesPanel({ lesson, video }: { lesson?: number; video?: number }) {
  const query = lesson ? `lesson=${lesson}` : `video=${video}`;
  const { data, mutate } = useApi<Paginated<Note>>(`progress/notes/?${query}`);
  const [busy, setBusy] = useState(false);

  async function add(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = Object.fromEntries(new FormData(form).entries()) as Record<string, string>;
    if (!f.body.trim()) return;
    setBusy(true);
    try {
      await post("progress/notes/", { title: f.title || f.body.slice(0, 40), body: f.body, lesson: lesson ?? null, video: video ?? null });
      form.reset();
      void mutate();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">📝 আমার নোট</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <form onSubmit={add} className="space-y-2">
          <Input name="title" placeholder="শিরোনাম (ঐচ্ছিক)" />
          <Textarea name="body" rows={3} dir="auto" placeholder="এখানে নোট লিখুন — বাংলা বা আরবি" required />
          <Button type="submit" size="sm" disabled={busy}>নোট সংরক্ষণ</Button>
        </form>
        {data?.results.map((n) => (
          <div key={n.id} className="rounded-lg border p-3">
            <div className="flex items-start justify-between gap-2">
              <p className="font-semibold">{n.pinned && "📌 "}{n.title}</p>
              <div className="flex gap-1">
                <Button variant="ghost" size="icon-sm" aria-label="পিন" onClick={async () => { await patch(`progress/notes/${n.id}/`, { pinned: !n.pinned }); void mutate(); }}>
                  <Pin />
                </Button>
                <Button variant="ghost" size="icon-sm" aria-label="মুছুন" onClick={async () => { await del(`progress/notes/${n.id}/`); void mutate(); }}>
                  <Trash2 />
                </Button>
              </div>
            </div>
            <p dir="auto" className="whitespace-pre-line text-sm">{n.body}</p>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
