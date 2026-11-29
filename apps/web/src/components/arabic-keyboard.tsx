"use client";

import { Delete } from "lucide-react";

import { Button } from "@/components/ui/button";

const ROWS = [
  ["ض", "ص", "ث", "ق", "ف", "غ", "ع", "ه", "خ", "ح", "ج"],
  ["ش", "س", "ي", "ب", "ل", "ا", "ت", "ن", "م", "ك", "ط"],
  ["ذ", "ء", "ؤ", "ر", "ى", "ة", "و", "ز", "ظ", "د"],
  ["أ", "إ", "آ", "ئ", "لا"],
];

/** On-screen Arabic keyboard for learners whose phone has no Arabic keyboard installed. */
export function ArabicKeyboard({ onKey, onBackspace }: { onKey: (k: string) => void; onBackspace: () => void }) {
  return (
    <div dir="rtl" lang="ar" className="space-y-1.5 rounded-xl border bg-muted/50 p-2" aria-label="আরবি কিবোর্ড">
      {ROWS.map((row, i) => (
        <div key={i} className="flex flex-wrap justify-center gap-1">
          {row.map((k) => (
            <button
              key={k}
              type="button"
              onClick={() => onKey(k)}
              className="arabic h-10 min-w-9 rounded-md border bg-card px-1.5 text-xl leading-none shadow-sm active:scale-95"
            >
              {k}
            </button>
          ))}
        </div>
      ))}
      <div className="flex justify-center gap-1">
        <Button type="button" variant="outline" className="h-10 flex-1 max-w-56" onClick={() => onKey(" ")}>
          স্পেস
        </Button>
        <Button type="button" variant="outline" className="h-10" onClick={onBackspace} aria-label="মুছুন">
          <Delete />
        </Button>
      </div>
    </div>
  );
}
