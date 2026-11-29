"use client";

import { Bookmark, BookmarkCheck } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { AudioButton } from "@/components/audio-button";
import { SpeakCheck } from "@/components/speak-check";
import { ArabicText, BengaliText, EnglishHint, RegisterBadge } from "@/components/text";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { errorMessage, post } from "@/lib/api";
import type { Expression, Vocabulary } from "@/lib/types";

export const REGION_BN: Record<string, string> = {
  najdi: "নজদি (রিয়াদ)", hijazi: "হিজাজি (জেদ্দা/মক্কা)", eastern: "পূর্বাঞ্চল", southern: "দক্ষিণাঞ্চল",
};

const POS_BN: Record<string, string> = {
  noun: "বিশেষ্য", verb: "ক্রিয়া", adjective: "বিশেষণ", pronoun: "সর্বনাম", particle: "অব্যয়", phrase: "বাক্যাংশ",
  letter: "অক্ষর", number: "সংখ্যা",
};

export function VocabCard({ word, onSaved }: { word: Vocabulary; onSaved?: () => void }) {
  const [saved, setSaved] = useState(word.is_saved);
  const [busy, setBusy] = useState(false);

  async function save() {
    setBusy(true);
    try {
      await post("vocabulary/saved/", { vocabulary: word.id });
      setSaved(true);
      toast.success("শব্দটি রিভিশনের তালিকায় যোগ হয়েছে।");
      onSaved?.();
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="h-full">
      <CardContent className="flex h-full flex-col gap-2">
        <div className="flex items-start justify-between gap-2">
          <div className="flex gap-1.5">
            <AudioButton text={word.arabic} audio={word.audio} size="icon-sm" />
            {word.part_of_speech !== "letter" && (
              <Button variant="ghost" size="icon-sm" onClick={save} disabled={saved || busy} aria-label="শব্দ সংরক্ষণ করুন" title="রিভিশনের জন্য সংরক্ষণ">
                {saved ? <BookmarkCheck className="text-emerald" /> : <Bookmark />}
              </Button>
            )}
          </div>
          <ArabicText size="lg" className="text-right">{word.arabic}</ArabicText>
        </div>
        <BengaliText className="text-sm text-muted-foreground">উচ্চারণ: {word.pronunciation_bn}</BengaliText>
        <BengaliText className="text-lg font-semibold">{word.meaning_bn}</BengaliText>
        <EnglishHint>{word.meaning_en}</EnglishHint>
        <div className="mt-auto flex flex-wrap gap-1.5 pt-1 text-xs text-muted-foreground">
          {POS_BN[word.part_of_speech] && <span className="rounded bg-muted px-1.5 py-0.5">{POS_BN[word.part_of_speech]}</span>}
          {word.gender && <span className="rounded bg-muted px-1.5 py-0.5">{word.gender === "m" ? "পুংলিঙ্গ" : "স্ত্রীলিঙ্গ"}</span>}
          {word.register !== "both" && <RegisterBadge register={word.register} />}
        </div>
        {word.example_arabic && (
          <div className="rounded-lg bg-muted/60 p-2">
            <div className="flex items-center justify-end gap-2">
              <AudioButton text={word.example_arabic} audio={word.audio} purpose="example" size="icon-sm" />
              <ArabicText size="sm">{word.example_arabic}</ArabicText>
            </div>
            {word.example_bn && <BengaliText className="text-sm">{word.example_bn}</BengaliText>}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

/** All eight required fields: Arabic, Bengali pronunciation, meaning, English, audio, example, Fusha, Saudi. */
export function ExpressionCard({ e, practice = true }: { e: Expression; practice?: boolean }) {
  return (
    <Card>
      <CardContent className="space-y-3">
        <div className="flex items-start justify-between gap-3">
          <div className="flex flex-col items-start gap-2">
            <div className="flex flex-wrap gap-1">
              <RegisterBadge register={e.register} />
              {e.region && e.region !== "general" && (
                <span className="rounded-full bg-muted px-2.5 py-0.5 text-xs text-muted-foreground">📍 {REGION_BN[e.region] ?? e.region_label}</span>
              )}
            </div>
            <AudioButton text={e.arabic} audio={e.audio} size="sm" label="শুনুন" />
          </div>
          <ArabicText size="lg" className="text-right font-medium">{e.arabic}</ArabicText>
        </div>
        <div>
          <BengaliText className="text-sm text-muted-foreground">উচ্চারণ: <span className="font-medium text-foreground">{e.pronunciation_bn}</span></BengaliText>
          <BengaliText className="text-lg font-semibold">{e.meaning_bn}</BengaliText>
          <EnglishHint>{e.meaning_en}</EnglishHint>
        </div>

        {e.example_arabic && (
          <div className="rounded-lg border bg-muted/40 p-3">
            <p className="mb-1 text-xs font-semibold text-muted-foreground">বাস্তব উদাহরণ</p>
            <div className="flex items-center justify-end gap-2">
              <AudioButton text={e.example_arabic} audio={e.audio} purpose="example" size="icon-sm" />
              <ArabicText size="sm">{e.example_arabic}</ArabicText>
            </div>
            {e.example_pronunciation_bn && <BengaliText className="text-sm text-muted-foreground">উচ্চারণ: {e.example_pronunciation_bn}</BengaliText>}
            {e.example_bn && <BengaliText className="text-sm">{e.example_bn}</BengaliText>}
          </div>
        )}

        <div className="grid gap-2 sm:grid-cols-2">
          <div className="rounded-lg bg-secondary p-2.5">
            <p className="text-xs font-semibold text-muted-foreground">🔵 ফুসহা (প্রমিত)</p>
            <ArabicText size="sm">{e.fusha_equivalent || "—"}</ArabicText>
          </div>
          <div className="rounded-lg bg-accent p-2.5">
            <p className="text-xs font-semibold text-accent-foreground">🟢 সৌদি কথ্য</p>
            <ArabicText size="sm">{e.saudi_equivalent || "—"}</ArabicText>
          </div>
        </div>
        {e.variants.length > 0 && (
          <div className="rounded-lg border border-dashed p-2.5">
            <p className="mb-1 text-xs font-semibold text-muted-foreground">📍 অঞ্চলভেদে অন্য রূপ</p>
            <ul className="space-y-1">
              {e.variants.map((v) => (
                <li key={v.id} className="flex items-center justify-between gap-2">
                  <span className="text-sm">
                    <span className="font-medium">{REGION_BN[v.region] ?? v.region_label}</span>
                    <span className="text-muted-foreground"> · {v.pronunciation_bn}</span>
                  </span>
                  <span className="flex items-center gap-1">
                    <ArabicText as="span" size="sm">{v.arabic}</ArabicText>
                    <AudioButton text={v.arabic} audio={v.audio} size="icon-sm" />
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}
        {e.usage_note_bn && <BengaliText className="text-sm text-muted-foreground">💡 {e.usage_note_bn}</BengaliText>}
        {practice && <SpeakCheck target={e.arabic} compact />}
      </CardContent>
    </Card>
  );
}
