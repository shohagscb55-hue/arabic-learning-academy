"use client";

import { Keyboard, Loader2, Mic, SendHorizonal, Square } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { ArabicKeyboard } from "@/components/arabic-keyboard";
import { LessonMarkdown } from "@/components/lesson-markdown";
import { ErrorState, LoadingState } from "@/components/states";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage, post, useApi } from "@/lib/api";
import { listenArabic, sttSupported } from "@/lib/speech";
import { useMounted } from "@/lib/use-mounted";
import type { AIConversation, AIMessage } from "@/lib/types";
import { cn } from "@/lib/utils";

const STARTERS: Record<string, string[]> = {
  free: ["আরবিতে নিজের পরিচয় কীভাবে দেব?", "'আবগা' আর 'উরীদু'-এর পার্থক্য কী?", "সৌদিতে ধন্যবাদ কীভাবে বলে?"],
  quiz: ["আমাকে আজকের শব্দগুলো থেকে প্রশ্ন করুন", "সর্বনাম নিয়ে অনুশীলন করান"],
  roleplay: ["শুরু করুন", "আস-সালামু আলাইকুম"],
  lesson: ["পাঠটি শুরু করুন"],
};

export function ChatView({ id }: { id: string }) {
  const { data: conv, error, isLoading, mutate } = useApi<AIConversation>(`ai/conversations/${id}/`, {
    // Local messages are appended to this snapshot, so don't refetch it behind the learner's back.
    revalidateIfStale: false,
    revalidateOnReconnect: false,
  });
  // Messages sent in this session are appended to the ones loaded from the server.
  const [local, setLocal] = useState<AIMessage[]>([]);
  const tempId = useRef(0);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [kb, setKb] = useState(false);
  const [listening, setListening] = useState(false);
  const stopRef = useRef<() => void>(() => undefined);
  const endRef = useRef<HTMLDivElement>(null);
  const mounted = useMounted();

  const messages = [...(conv?.messages ?? []), ...local];
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages.length, busy]);

  async function send(content: string, inputMode: "text" | "speech" = "text") {
    if (!content.trim() || busy) return;
    setErr(null);
    setBusy(true);
    tempId.current -= 1;
    const optimistic: AIMessage = { id: tempId.current, role: "user", content, input_mode: inputMode, created_at: "" };
    setLocal((m) => [...m, optimistic]);
    setText("");
    try {
      const reply = await post<AIMessage>(`ai/conversations/${id}/send/`, { content, input_mode: inputMode });
      setLocal((m) => [...m, reply]);
    } catch (e) {
      setLocal((m) => m.filter((x) => x.id !== optimistic.id));
      setText(content);
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  function mic() {
    if (listening) return stopRef.current();
    setListening(true);
    stopRef.current = listenArabic(
      (r) => void send(r.transcript, "speech"),
      (m) => setErr(m),
      () => setListening(false),
    );
  }

  if (isLoading) return <LoadingState rows={3} />;
  if (error || !conv) return <ErrorState error={error} onRetry={() => mutate()} />;

  return (
    <div className="mx-auto flex h-[calc(100dvh-7rem)] max-w-3xl flex-col lg:h-[calc(100dvh-4rem)]">
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="min-w-0">
          <Link href="/ai-teacher" className="text-sm text-muted-foreground hover:underline">← AI শিক্ষক</Link>
          <h1 dir="auto" className="truncate text-lg font-bold">{conv.title || conv.lesson_title_bn || "নতুন আলাপ"}</h1>
        </div>
        <span className="shrink-0 rounded-full bg-accent px-3 py-1 text-xs text-accent-foreground">{conv.mode_label}</span>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto rounded-xl border bg-card p-3 sm:p-4" aria-live="polite">
        {messages.length === 0 && (
          <div className="space-y-3 py-6 text-center">
            <p dir="rtl" lang="ar" className="arabic text-3xl text-emerald">مَرْحَبًا</p>
            <p className="text-muted-foreground">উস্তাদকে কিছু লিখুন বা 🎤 চেপে আরবিতে বলুন।</p>
            <div className="flex flex-wrap justify-center gap-2">
              {(STARTERS[conv.mode] ?? STARTERS.free).map((s) => (
                <button key={s} onClick={() => send(s)} className="rounded-full border bg-background px-3 py-1.5 text-sm hover:bg-muted">{s}</button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m) => (
          <div key={m.id} className={cn("flex", m.role === "user" ? "justify-end" : "justify-start")}>
            <div className={cn("max-w-[90%] rounded-2xl px-4 py-2.5", m.role === "user" ? "bg-primary text-primary-foreground" : "bg-muted")}>
              {m.role === "assistant" ? (
                <LessonMarkdown>{m.content}</LessonMarkdown>
              ) : (
                <p dir="auto" className="whitespace-pre-line">{m.input_mode === "speech" && "🎤 "}{m.content}</p>
              )}
            </div>
          </div>
        ))}
        {busy && (
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 className="size-4 animate-spin" /> উস্তাদ লিখছেন…
          </div>
        )}
        <div ref={endRef} />
      </div>

      {err && <p role="alert" className="mt-2 rounded-lg bg-destructive/10 p-2 text-sm text-destructive">{err}</p>}
      {kb && <div className="mt-2"><ArabicKeyboard onKey={(k) => setText((t) => t + k)} onBackspace={() => setText((t) => t.slice(0, -1))} /></div>}

      <form onSubmit={(e: FormEvent) => { e.preventDefault(); void send(text); }} className="mt-2 flex items-end gap-2">
        <Textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void send(text); } }}
          dir="auto"
          rows={1}
          placeholder="বাংলা বা আরবিতে লিখুন…"
          className="max-h-32 min-h-11 flex-1 resize-none text-base"
          maxLength={4000}
        />
        <Button type="button" variant="outline" size="icon-lg" onClick={() => setKb((k) => !k)} aria-label="আরবি কিবোর্ড"><Keyboard /></Button>
        {mounted && sttSupported() && (
          <Button type="button" variant={listening ? "destructive" : "outline"} size="icon-lg" onClick={mic} aria-label={listening ? "থামান" : "আরবিতে বলুন"} disabled={busy}>
            {listening ? <Square /> : <Mic />}
          </Button>
        )}
        <Button type="submit" size="icon-lg" disabled={busy || !text.trim()} aria-label="পাঠান" className="bg-emerald text-emerald-foreground hover:bg-emerald/90">
          <SendHorizonal />
        </Button>
      </form>
    </div>
  );
}
