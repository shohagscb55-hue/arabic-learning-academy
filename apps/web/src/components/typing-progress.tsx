"use client";

import { Keyboard, Timer } from "lucide-react";
import Link from "next/link";

import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { useApi } from "@/lib/api";
import type { components } from "@/lib/api-schema";
import { bnNum } from "@/lib/labels";
import { keyLabel } from "@/lib/typing";
import { cn } from "@/lib/utils";

type Stats = components["schemas"]["TypingStats"];

const DAY_BN = ["রবি", "সোম", "মঙ্গল", "বুধ", "বৃহঃ", "শুক্র", "শনি"];
const num = (v: string | null | undefined, digits = 1) => (v == null ? "—" : bnNum(Number(v).toFixed(digits)));
const dayName = (iso: string) => DAY_BN[new Date(`${iso}T12:00:00`).getDay()];

function Tile({ value, label }: { value: string; label: string }) {
  return (
    <div className="rounded-xl bg-muted/60 p-3">
      <p className="text-2xl font-bold">{value}</p>
      <p className="text-sm text-muted-foreground">{label}</p>
    </div>
  );
}

/** Small card for the main dashboard: lessons done, best speed, practice time. */
export function TypingProgressCard() {
  const { data: s } = useApi<Stats>("typing/stats/");
  if (!s) return null;
  const started = s.sessions > 0;
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><Keyboard className="size-5" /> আরবি টাইপিং</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {started ? (
          <>
            <div className="space-y-1">
              <div className="flex justify-between text-sm">
                <span>শেষ করা পাঠ</span>
                <span className="text-muted-foreground">{bnNum(s.lessons_completed)} / {bnNum(s.lessons_total)}</span>
              </div>
              <Progress value={s.lessons_total ? (s.lessons_completed / s.lessons_total) * 100 : 0} />
            </div>
            <p className="text-sm text-muted-foreground">
              টেস্টে সেরা গতি: <strong className="text-foreground">{num(s.best_test_wpm)}</strong> শব্দ/মিনিট ·
              মোট অনুশীলন: {bnNum(s.practice_minutes)} মিনিট
            </p>
          </>
        ) : (
          <p className="text-sm text-muted-foreground">আরবি টাইপ করা শিখুন — প্রতিটি অক্ষর চাপলেই তার নাম শুনবেন।</p>
        )}
        <div className="flex flex-wrap gap-2">
          <Link href="/typing/lessons" className={buttonVariants({ size: "sm" })}>{started ? "পাঠ চালিয়ে যান" : "শুরু করুন"}</Link>
          <Link href="/typing/test" className={buttonVariants({ size: "sm", variant: "outline" })}><Timer /> টেস্ট</Link>
          {started && <Link href="/progress#typing" className={buttonVariants({ size: "sm", variant: "ghost" })}>বিস্তারিত</Link>}
        </div>
      </CardContent>
    </Card>
  );
}

/** Daily bars for the last 14 days: one value per day, the day's number written on top. */
function DayBars({ days, value, label, format, tone }: {
  days: Stats["daily"];
  value: (d: Stats["daily"][number]) => number | null;
  label: string;
  format: (n: number) => string;
  tone: string;
}) {
  const max = Math.max(1, ...days.map((d) => value(d) ?? 0));
  return (
    <figure className="space-y-2">
      <figcaption className="text-sm font-medium">{label}</figcaption>
      <div className="flex items-end gap-1" role="list" aria-label={label}>
        {days.map((d) => {
          const v = value(d);
          return (
            <div key={d.date} role="listitem" className="flex min-w-0 flex-1 flex-col items-center gap-1"
                 aria-label={`${d.date}: ${v == null ? "অনুশীলন নেই" : format(v)}`}>
              <span className="h-4 text-[0.65rem] leading-4 text-muted-foreground">{v ? format(v) : ""}</span>
              <div className="flex h-20 w-full items-end overflow-hidden rounded bg-muted">
                {v ? <div className={cn("w-full rounded", tone)} style={{ height: `${Math.max(6, (v / max) * 100)}%` }} /> : null}
              </div>
              <span className="text-[0.65rem] text-muted-foreground">{dayName(d.date)}</span>
            </div>
          );
        })}
      </div>
    </figure>
  );
}

/** The letters typed wrong most often (from lessons and tests), with what was typed instead and where the key is. */
export function DifficultLetters({ letters }: { letters: Stats["difficult_letters"] }) {
  return (
    <div className="space-y-2">
      <p className="text-sm font-medium">যে অক্ষরগুলোতে বেশি ভুল হয়</p>
      {letters.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          এখনো যথেষ্ট তথ্য নেই — পাঠ আর টেস্ট দিতে থাকুন। কোনো অক্ষর অন্তত ৫ বার লেখার পর তাতে ২ বা বেশি ভুল হলে এখানে দেখাবে।
        </p>
      ) : (
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {letters.map((l) => {
            const key = keyLabel(l.character);
            return (
              <div key={l.character} className="flex items-center gap-3 rounded-lg border p-3">
                <span lang="ar" className="arabic flex size-14 shrink-0 items-center justify-center rounded-xl bg-red-50 text-4xl text-red-700 dark:bg-red-950/40 dark:text-red-300">
                  {l.character}
                </span>
                <div className="min-w-0 space-y-0.5 text-sm">
                  <p className="font-medium">{l.name_bn} — {bnNum(Number(l.error_rate).toFixed(0))}% ভুল</p>
                  <p className="text-xs text-muted-foreground">{bnNum(l.attempts)} বারের মধ্যে {bnNum(l.mistakes)} বার ভুল</p>
                  {l.typed_instead.length > 0 && (
                    <p className="text-xs text-muted-foreground">
                      ভুল করে লেখেন:{" "}
                      {l.typed_instead.map((c) => (
                        <span key={c} lang="ar" className="arabic mx-0.5 text-base">{c === " " ? "স্পেস" : c}</span>
                      ))}
                    </p>
                  )}
                  {key && <p className="text-xs text-muted-foreground">কিবোর্ডে: <kbd className="rounded border px-1">{key}</kbd></p>}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

/** Full typing section for the progress page. */
export function TypingProgressSection() {
  const { data: s } = useApi<Stats>("typing/stats/");
  if (!s) return null;
  return (
    <Card id="typing" className="scroll-mt-20">
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-lg"><Keyboard className="size-5" /> আরবি টাইপিং</CardTitle>
      </CardHeader>
      <CardContent className="space-y-6">
        {s.sessions === 0 ? (
          <p className="text-sm text-muted-foreground">
            এখনো টাইপিং অনুশীলন করেননি।{" "}
            <Link href="/typing/lessons" className="text-primary underline">টাইপিং পাঠ শুরু করুন</Link>
          </p>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <Tile value={`${bnNum(s.lessons_completed)} / ${bnNum(s.lessons_total)}`} label="শেষ করা পাঠ" />
              <Tile value={num(s.best_test_wpm)} label="টেস্টে সেরা গতি (শব্দ/মিনিট)" />
              <Tile value={s.recent_test_accuracy == null ? "—" : `${num(s.recent_test_accuracy)}%`} label="সাম্প্রতিক টেস্টে নির্ভুলতা" />
              <Tile value={bnNum(s.practice_minutes)} label="মোট অনুশীলন (মিনিট)" />
            </div>

            <div className="grid gap-6 lg:grid-cols-2">
              <DayBars days={s.daily} label="গত ১৪ দিনের সেরা গতি (শব্দ/মিনিট)" tone="bg-emerald"
                       value={(d) => (d.best_wpm == null ? null : Number(d.best_wpm))} format={(n) => bnNum(Math.round(n))} />
              <DayBars days={s.daily} label="গত ১৪ দিনের অনুশীলন (মিনিট)" tone="bg-sky-500"
                       value={(d) => d.minutes || null} format={(n) => bnNum(n)} />
            </div>
            <p className="text-xs text-muted-foreground">
              গতি = প্রতি মিনিটে সঠিক অক্ষর ÷ ৫ (৫টি অক্ষর = ১ শব্দ)। পাঠ আর টেস্ট দুটোই ধরা হয়েছে।
            </p>

            <DifficultLetters letters={s.difficult_letters} />

            <div className="space-y-2">
              <p className="text-sm font-medium">স্তর অনুযায়ী পাঠ</p>
              {s.levels.map((l) => (
                <div key={l.level} className="flex items-center gap-2 text-sm">
                  <span className="w-44 shrink-0 truncate">স্তর {bnNum(l.level)}: {l.label}</span>
                  <div className="h-3 flex-1 overflow-hidden rounded bg-muted">
                    <div className="h-full rounded bg-emerald" style={{ width: `${(l.completed / Math.max(1, l.total)) * 100}%` }} />
                  </div>
                  <span className="w-12 text-right text-muted-foreground">{bnNum(l.completed)}/{bnNum(l.total)}</span>
                </div>
              ))}
            </div>
          </>
        )}
        <div className="flex flex-wrap gap-2">
          <Link href="/typing/lessons" className={buttonVariants({ size: "sm", variant: "outline" })}>টাইপিং পাঠ</Link>
          <Link href="/typing/test" className={buttonVariants({ size: "sm", variant: "outline" })}><Timer /> টাইপিং টেস্ট</Link>
        </div>
      </CardContent>
    </Card>
  );
}
