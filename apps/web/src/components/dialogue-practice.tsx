"use client";

import { Eye, EyeOff } from "lucide-react";
import { useState } from "react";

import { AudioButton } from "@/components/audio-button";
import { ArabicText, BengaliText } from "@/components/text";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import type { Dialogue } from "@/lib/types";
import { cn } from "@/lib/utils";

/** Line-by-line dialogue with per-line listening; meanings can be hidden to test understanding. */
export function DialoguePractice({ dialogue }: { dialogue: Dialogue }) {
  const [hidden, setHidden] = useState(false);
  const [revealed, setRevealed] = useState<Set<number>>(new Set());

  return (
    <Card>
      <CardContent className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="font-semibold">{dialogue.title_bn}</p>
          <Button variant="outline" size="sm" onClick={() => { setHidden((h) => !h); setRevealed(new Set()); }}>
            {hidden ? <Eye /> : <EyeOff />} {hidden ? "অর্থ দেখান" : "অর্থ লুকিয়ে অনুশীলন"}
          </Button>
        </div>
        <ol className="space-y-2">
          {dialogue.lines.map((line, i) => {
            const showMeaning = !hidden || revealed.has(line.id);
            return (
              <li key={line.id} className={cn("rounded-lg border p-3", i % 2 ? "bg-muted/40" : "bg-card")}>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-2">
                    <span className="rounded-full bg-accent px-2 py-0.5 text-xs font-semibold text-accent-foreground">{line.speaker_bn}</span>
                    <AudioButton text={line.arabic} size="icon-sm" />
                  </div>
                  <ArabicText size="md" className="text-right">{line.arabic}</ArabicText>
                </div>
                {line.pronunciation_bn && <BengaliText className="text-sm text-muted-foreground">উচ্চারণ: {line.pronunciation_bn}</BengaliText>}
                {showMeaning ? (
                  <BengaliText className="text-sm font-medium">{line.meaning_bn}</BengaliText>
                ) : (
                  <button type="button" className="text-sm text-emerald underline"
                    onClick={() => setRevealed((r) => new Set(r).add(line.id))}>
                    আগে নিজে অর্থ ভাবুন, তারপর দেখুন
                  </button>
                )}
              </li>
            );
          })}
        </ol>
      </CardContent>
    </Card>
  );
}
