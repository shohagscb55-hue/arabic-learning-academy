"use client";

import { Mic, MicOff, Square } from "lucide-react";
import { useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { errorMessage, post } from "@/lib/api";
import {
  listenArabic, pronunciationScore, recordingSupported, startRecording, sttSupported, transcribeOnServer,
} from "@/lib/speech";
import { useMounted } from "@/lib/use-mounted";
import { cn } from "@/lib/utils";

/**
 * Say the target phrase aloud; the browser recognises it (ar-SA) and we compare it with the
 * target, ignoring harakat. This is an approximate check, not a phonetic analysis.
 */
export function SpeakCheck({ target, onScore, compact = false }: { target: string; onScore?: (score: number, heard: string) => void; compact?: boolean }) {
  const [listening, setListening] = useState(false);
  const [result, setResult] = useState<{ score: number; heard: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const stopRef = useRef<() => void>(() => undefined);
  const startedAt = useRef(0);
  const mounted = useMounted();

  if (!mounted) {
    return (
      <Button type="button" variant="secondary" size={compact ? "sm" : "default"} disabled>
        <Mic /> 🎤 বলে দেখুন
      </Button>
    );
  }
  if (!sttSupported() && recordingSupported()) {
    return <ServerSpeakCheck target={target} onScore={onScore} compact={compact} />;
  }
  if (!sttSupported()) {
    return (
      <p className="flex items-center gap-2 text-sm text-muted-foreground">
        <MicOff className="size-4" /> কথা চেনার সুবিধা এই ব্রাউজারে নেই — Chrome ব্যবহার করুন।
      </p>
    );
  }

  function start() {
    setError(null);
    setResult(null);
    setListening(true);
    startedAt.current = Date.now();
    stopRef.current = listenArabic(
      (r) => {
        const score = pronunciationScore(target, r.alternatives);
        setResult({ score, heard: r.transcript });
        onScore?.(score, r.transcript);
        const minutes = Math.max(0.25, (Date.now() - startedAt.current) / 60000);
        void post("progress/activity/", { category: "speaking", minutes: Math.min(minutes, 2) }).catch(() => undefined);
      },
      (msg) => setError(msg),
      () => setListening(false),
    );
  }

  const verdict =
    result &&
    (result.score >= 85
      ? { text: "চমৎকার! উচ্চারণ ঠিক আছে। ✅", cls: "text-success" }
      : result.score >= 60
        ? { text: "কাছাকাছি হয়েছে। আরেকবার শুনে ধীরে বলুন। 🙂", cls: "text-amber-600 dark:text-amber-400" }
        : { text: "মিলেনি। 🔊 শুনে আবার চেষ্টা করুন।", cls: "text-destructive" });

  return (
    <div className={cn("space-y-2", compact && "space-y-1")}>
      <Button
        type="button"
        variant={listening ? "destructive" : "secondary"}
        size={compact ? "sm" : "default"}
        onClick={listening ? () => stopRef.current() : start}
        aria-label={listening ? "থামান" : "বলুন"}
      >
        {listening ? <Square /> : <Mic />}
        {listening ? "শুনছি… থামাতে চাপুন" : "🎤 বলে দেখুন"}
      </Button>
      {error && <p className="text-sm text-destructive">{error}</p>}
      {result && verdict && (
        <div className="rounded-lg bg-muted p-3 text-sm">
          <p className={cn("font-semibold", verdict.cls)}>
            {verdict.text} ({result.score}%)
          </p>
          <p className="mt-1 text-muted-foreground">
            শোনা গেছে:{" "}
            <span dir="rtl" lang="ar" className="arabic text-base text-foreground">
              {result.heard || "—"}
            </span>
          </p>
        </div>
      )}
    </div>
  );
}

/** Browsers without speech recognition (Firefox, many Android web views): record, then recognise on the server. */
function ServerSpeakCheck({ target, onScore, compact }: { target: string; onScore?: (score: number, heard: string) => void; compact: boolean }) {
  const [state, setState] = useState<"idle" | "recording" | "checking">("idle");
  const [result, setResult] = useState<{ score: number; heard: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const recorder = useRef<{ stop: () => Promise<Blob> } | null>(null);

  async function toggle() {
    setError(null);
    if (state === "idle") {
      try {
        recorder.current = await startRecording();
        setResult(null);
        setState("recording");
      } catch {
        setError("মাইক্রোফোন চালু করা যায়নি। অনুমতি দিন।");
      }
      return;
    }
    if (state !== "recording" || !recorder.current) return;
    setState("checking");
    try {
      const heard = await transcribeOnServer(await recorder.current.stop());
      const score = pronunciationScore(target, [heard]);
      setResult({ score, heard });
      onScore?.(score, heard);
      void post("progress/activity/", { category: "speaking", minutes: 0.5 }).catch(() => undefined);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setState("idle");
    }
  }

  return (
    <div className={cn("space-y-2", compact && "space-y-1")}>
      <Button type="button" variant={state === "recording" ? "destructive" : "secondary"} size={compact ? "sm" : "default"}
              onClick={toggle} disabled={state === "checking"}>
        {state === "recording" ? <Square /> : <Mic />}
        {state === "recording" ? "রেকর্ড হচ্ছে… থামাতে চাপুন" : state === "checking" ? "যাচাই হচ্ছে…" : "🎤 বলে দেখুন"}
      </Button>
      {error && <p className="text-sm text-destructive">{error}</p>}
      {result && (
        <p className="rounded-lg bg-muted p-3 text-sm">
          {result.score >= 85 ? "চমৎকার! ✅" : result.score >= 60 ? "কাছাকাছি হয়েছে 🙂" : "মিলেনি — আবার চেষ্টা করুন।"}{" "}
          <span className="text-muted-foreground">শোনা গেছে: <span dir="rtl" lang="ar" className="arabic">{result.heard || "—"}</span> ({result.score}%)</span>
        </p>
      )}
    </div>
  );
}

