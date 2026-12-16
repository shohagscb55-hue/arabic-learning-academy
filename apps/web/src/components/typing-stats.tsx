import { bnNum } from "@/lib/labels";

/** Speed and accuracy of one finished practice. WPM is always labelled with how it is counted. */
export function TypingStats({ wpm, cpm, accuracy, seconds, mistakes }: {
  wpm: number; cpm: number; accuracy: number; seconds: number; mistakes: number;
}) {
  const items = [
    [bnNum(wpm.toFixed(1)), "শব্দ/মিনিট", "৫টি অক্ষর = ১ শব্দ ধরে হিসাব"],
    [bnNum(cpm.toFixed(0)), "অক্ষর/মিনিট", "সঠিক অক্ষর"],
    [`${bnNum(accuracy.toFixed(1))}%`, "নির্ভুলতা", `ভুল চাপ: ${bnNum(mistakes)}টি`],
    [`${bnNum(Math.floor(seconds / 60))}:${bnNum(String(seconds % 60).padStart(2, "0"))}`, "সময়", "মিনিট:সেকেন্ড"],
  ];
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {items.map(([value, label, note]) => (
        <div key={label} className="rounded-lg border p-3 text-center">
          <p className="text-2xl font-bold">{value}</p>
          <p className="bengali text-sm">{label}</p>
          <p className="bengali text-xs text-muted-foreground">{note}</p>
        </div>
      ))}
    </div>
  );
}
