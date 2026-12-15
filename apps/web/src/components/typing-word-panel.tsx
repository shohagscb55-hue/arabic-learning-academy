"use client";

import { AlertTriangle, Loader2, RotateCcw, Volume2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { WordInfo } from "@/lib/use-word-pronunciation";

const SOURCE_BN = {
  recording: "সাইটের রেকর্ডিং",
  server: "আমাদের সার্ভারের কণ্ঠ",
  device: "আপনার ডিভাইসের কণ্ঠ (সৌদি কথ্য শব্দ)",
} as const;

/** The last completed word: Arabic, Bengali pronunciation and meaning, and its audio. */
export function TypingWordPanel({ info, onReplay, onRetry }: { info: WordInfo | null; onReplay: () => void; onRetry: () => void }) {
  if (!info) {
    return <p className="bengali text-sm text-muted-foreground">একটি শব্দ লিখে Space চাপুন — পুরো শব্দটি শুনবেন, সাথে উচ্চারণ আর অর্থ।</p>;
  }
  const m = info.match;
  return (
    <div className="space-y-2">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p lang="ar" dir="rtl" className="arabic text-3xl">{m?.exact ? m.arabic : info.word}</p>
          {m && <p className="bengali text-lg font-semibold">{m.pronunciation_bn}</p>}
          {m && <p className="bengali text-sm">অর্থ: {m.meaning_bn}</p>}
          {m && !m.exact && (
            <p className="bengali text-xs text-muted-foreground">
              কাছাকাছি মিল: <span lang="ar" className="arabic">{m.arabic}</span>
            </p>
          )}
          {!m && info.status !== "loading" && (
            <p className="bengali text-sm text-muted-foreground">এই শব্দটি আমাদের পাঠে নেই — অর্থ দেখানো যাচ্ছে না।</p>
          )}
        </div>
        {info.status === "loading" ? (
          <Loader2 className="size-5 shrink-0 animate-spin text-muted-foreground" aria-label="আনা হচ্ছে" />
        ) : info.status === "ready" ? (
          <Button type="button" size="icon" variant="outline" onClick={onReplay} aria-label="শব্দটি আবার শুনুন"><Volume2 /></Button>
        ) : (
          <Button type="button" size="sm" variant="outline" onClick={onRetry}><RotateCcw /> আবার চেষ্টা</Button>
        )}
      </div>
      {info.status === "error" && (
        <p role="alert" className="bengali text-sm text-destructive">{info.error} টাইপ করা চালিয়ে যান — পরে “আবার চেষ্টা” চাপুন।</p>
      )}
      {info.source && <p className="bengali text-xs text-muted-foreground">উচ্চারণ: {SOURCE_BN[info.source]}</p>}
      {info.diacritized && (
        <p className="bengali flex items-start gap-1 rounded-lg border border-amber-300 bg-amber-50 p-2 text-xs dark:border-amber-700 dark:bg-amber-950/40">
          <AlertTriangle className="mt-0.5 size-3.5 shrink-0" />
          <span>হরকত ছাড়া লেখা — কণ্ঠ নিজে হরকত বসিয়ে পড়েছে: <span lang="ar" className="arabic text-base">{info.diacritized}</span>। ভুল হতে পারে।</span>
        </p>
      )}
    </div>
  );
}
