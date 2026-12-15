"use client";

import { CornerDownLeft, Delete } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { KEY_ROWS } from "@/lib/typing";
import { cn } from "@/lib/utils";

/** Show a combining mark on a dotted circle so it is visible on its own key. */
const show = (c: string) => (/^[ً-ْٰ]$/.test(c) ? `◌${c}` : c);

/**
 * The standard Windows "Arabic (101)" keyboard: the Arabic character on each key, the English key under it.
 * `pressed` is the physical key code to highlight (from the real keyboard or a click); `hint` marks the key to press
 * next in a lesson.
 */
export function TypingKeyboard({ pressed, hint = null, shiftHeld, onKey, onBackspace, onEnter }: {
  pressed: string | null;
  hint?: { code: string; shift: boolean } | null;
  shiftHeld: boolean;
  onKey: (text: string, code: string) => void;
  onBackspace: () => void;
  onEnter: () => void;
}) {
  const [shiftLatched, setShiftLatched] = useState(false);
  const shift = shiftHeld || shiftLatched;

  return (
    <div dir="ltr" className="space-y-1.5 rounded-xl border bg-muted/50 p-2 select-none" aria-label="আরবি কিবোর্ড (Arabic 101)">
      {KEY_ROWS.map((row, i) => (
        <div key={i} className={cn("flex justify-center gap-1", i === 0 && "justify-start")}>
          {row.map((k) => {
            const char = shift ? k.shift : k.base;
            return (
              <button
                key={k.code}
                type="button"
                disabled={!char}
                onMouseDown={(e) => e.preventDefault()} // keep the cursor in the text box
                onClick={() => {
                  if (!char) return;
                  onKey(char, k.code);
                  setShiftLatched(false);
                }}
                aria-label={char ? `${char} (${k.latin})` : k.latin}
                className={cn(
                  "flex h-12 min-w-0 flex-1 basis-0 flex-col items-center justify-center rounded-md border bg-card shadow-sm transition-colors sm:max-w-14",
                  "active:scale-95 disabled:opacity-40",
                  hint?.code === k.code && "ring-2 ring-amber-400",
                  pressed === k.code && "border-emerald-500 bg-emerald-100 dark:bg-emerald-900/60",
                  i === 0 && "max-w-14",
                )}
              >
                <span lang="ar" className="arabic text-xl leading-none">{char ? show(char) : ""}</span>
                <span className="text-[10px] leading-none text-muted-foreground">{k.latin}</span>
              </button>
            );
          })}
        </div>
      ))}
      <div className="flex justify-center gap-1">
        <Button type="button" variant={shift ? "default" : "outline"} className={cn("h-11", hint?.shift && "ring-2 ring-amber-400")}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => setShiftLatched((s) => !s)} aria-pressed={shift}>
          Shift (হরকত)
        </Button>
        <Button type="button" variant="outline" className={cn("h-11 max-w-64 flex-1", hint?.code === "Space" && "ring-2 ring-amber-400", pressed === "Space" && "bg-emerald-100 dark:bg-emerald-900/60")}
                onMouseDown={(e) => e.preventDefault()} onClick={() => onKey(" ", "Space")}>
          স্পেস
        </Button>
        <Button type="button" variant="outline" className="h-11" onMouseDown={(e) => e.preventDefault()} onClick={onBackspace} aria-label="মুছুন">
          <Delete />
        </Button>
        <Button type="button" variant="outline" className="h-11" onMouseDown={(e) => e.preventDefault()} onClick={onEnter} aria-label="নতুন লাইন">
          <CornerDownLeft />
        </Button>
      </div>
    </div>
  );
}
