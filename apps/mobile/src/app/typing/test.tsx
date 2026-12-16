import { useEffect, useMemo, useRef, useState } from "react";
import { View } from "react-native";

import {
  DifficultLetters, ResultStats, SettingSwitch, TargetText, Tiles, TypingBox, bn, useTypingSettings,
} from "@/components/typing";
import { Button, Card, ErrorView, H, Loading, Screen, T, useTheme } from "@/components/ui";
import { errorText, post } from "@/lib/api";
import type { components } from "@/lib/api-schema";
import { playSound, preloadSounds, stopSounds } from "@/lib/letter-sound";
import {
  buildTestText, classify, compareUnits, lessonUnits, lessonWords, newMistakes, tallyLetters, testItems, testScore,
  type LetterTally,
} from "@/lib/typing";
import { useApi } from "@/lib/use-api";

type Lesson = components["schemas"]["TypingLesson"];
type Letter = components["schemas"]["ArabicLetter"];
type Session = components["schemas"]["TypingSession"];
type Stats = components["schemas"]["TypingStats"];

const clock = (s: number) => `${bn(Math.floor(s / 60))}:${bn(String(Math.max(0, s) % 60).padStart(2, "0"))}`;

/** Timed typing test: 1, 2 or 5 minutes of shuffled words or phrases from the lessons. */
export default function TypingTestScreen() {
  const t = useTheme();
  const { data: lessons, error, isLoading, mutate } = useApi<Lesson[]>("typing/lessons/");
  const { data: letters } = useApi<Letter[]>("typing/letters/");
  const { data: stats, mutate: reloadStats } = useApi<Stats>("typing/stats/");
  const [settings, set] = useTypingSettings();
  const [minutes, setMinutes] = useState(1);
  const [kind, setKind] = useState<"words" | "sentences">("words");
  const [text, setText] = useState<string | null>(null);
  const [raw, setRaw] = useState("");
  const [typed, setTyped] = useState("");
  const [mistakes, setMistakes] = useState(0);
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [now, setNow] = useState(0);
  const [ended, setEnded] = useState(false);
  const [result, setResult] = useState<Session | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const prevRaw = useRef("");
  const latest = useRef({ typed: "", mistakes: 0 }); // read by the clock when the time is up
  const tally = useRef<Record<string, LetterTally>>({});
  const finishing = useRef(false);
  const [pending, setPending] = useState<[number, number, number, number] | null>(null);

  const items = useMemo(() => testItems(lessons ?? [], kind), [lessons, kind]);
  const target = useMemo(() => lessonUnits(text ?? "", false), [text]);
  const byChar = useMemo(() => new Map((letters ?? []).map((l) => [l.character, l])), [letters]);

  useEffect(() => { preloadSounds((letters ?? []).map((l) => l.audio_url)); }, [letters]);
  useEffect(() => () => stopSounds(), []);

  const save = async (args: [number, number, number, number]) => {
    const [seconds, correct, total, errors] = args;
    setSaveError(null);
    try {
      setResult(await post<Session>("typing/sessions/", {
        mode: "test", test_minutes: minutes, duration_seconds: Math.max(1, seconds), total_characters: total,
        correct_characters: correct, incorrect_characters: errors, finished: true, letters: tally.current,
      }));
      void reloadStats();
    } catch (e) {
      setSaveError(errorText(e));
    }
  };

  const finish = (at: number, since: number) => {
    if (finishing.current) return;
    finishing.current = true;
    setEnded(true);
    stopSounds();
    const score = testScore(target, latest.current.typed);
    const args: [number, number, number, number] = [
      Math.min(minutes * 60, Math.round((at - since) / 1000)), score.correct, score.typed, latest.current.mistakes];
    setPending(args);
    if (score.typed > 0) void save(args);
  };

  // The clock runs from the first key press; the test ends by itself when the time is up.
  useEffect(() => {
    if (!startedAt || ended) return;
    const timer = setInterval(() => {
      const at = Date.now();
      setNow(at);
      if (at - startedAt >= minutes * 60_000) finish(at, startedAt);
    }, 250);
    return () => clearInterval(timer);
  });

  const start = () => {
    setText(buildTestText(items, minutes * 60 * 8));
    setRaw(""); setTyped(""); setMistakes(0); setStartedAt(null); setEnded(false); setResult(null); setSaveError(null);
    prevRaw.current = ""; latest.current = { typed: "", mistakes: 0 }; tally.current = {};
    finishing.current = false; setPending(null);
  };

  const onChange = (value: string) => {
    if (ended || text === null) return;
    const ev = classify(prevRaw.current, value);
    prevRaw.current = value;
    setRaw(value);
    const units = lessonUnits(value, false, true);
    const errors = mistakes + newMistakes(target, typed, units);
    tallyLetters(tally.current, target, typed, units);
    setMistakes(errors);
    setTyped(units);
    latest.current = { typed: units, mistakes: errors };
    if (!startedAt && units) { const at = Date.now(); setStartedAt(at); setNow(at); }
    if (ev.type === "letter" && settings.letterSound) playSound(byChar.get(ev.char)?.audio_url);
  };

  if (isLoading) return <Loading />;
  if (error || !lessons) return <ErrorView message={error?.messageBn ?? "লোড করা যায়নি।"} onRetry={() => void mutate()} />;

  const running = text !== null && !ended;
  const left = startedAt ? Math.max(0, Math.ceil((startedAt + minutes * 60_000 - now) / 1000)) : minutes * 60;
  const states = compareUnits(target, typed);
  const hasError = states.slice(0, typed.length).includes("wrong");
  const nextChar = !hasError && typed.length < target.length ? target[typed.length] : null;
  const words = text ? lessonWords(text, false, typed) : [];
  let here = words.findIndex((w) => w.state === "current");
  if (here < 0) here = Math.max(0, words.findLastIndex((w) => w.state !== "pending"));
  const from = Math.max(0, here - 3);
  const correctSoFar = states.filter((s) => s === "correct").length;
  const liveWpm = startedAt ? correctSoFar / 5 / (Math.max(1000, now - startedAt) / 60000) : 0;

  return (
    <Screen>
      {!running && (
        <Card>
          <H level={3}>সময়</H>
          <View style={{ flexDirection: "row", gap: 8 }}>
            {[1, 2, 5].map((m) => (
              <View key={m} style={{ flex: 1 }}>
                <Button title={`${bn(m)} মিনিট`} variant={minutes === m ? "primary" : "outline"} onPress={() => setMinutes(m)} testID={`minutes-${m}`} />
              </View>
            ))}
          </View>
          <H level={3}>লেখা</H>
          <View style={{ flexDirection: "row", gap: 8 }}>
            <View style={{ flex: 1 }}><Button title="শব্দ" variant={kind === "words" ? "primary" : "outline"} onPress={() => setKind("words")} /></View>
            <View style={{ flex: 1 }}><Button title="কথা ও বাক্য" variant={kind === "sentences" ? "primary" : "outline"} onPress={() => setKind("sentences")} /></View>
          </View>
          <T muted size={13}>প্রথম অক্ষর চাপলেই ঘড়ি চলবে। হরকত আর বিরামচিহ্ন না দিলেও চলবে।</T>
          <Button title={pending ? "আবার টেস্ট দিন" : "টেস্ট শুরু করুন"} variant="accent" onPress={start} disabled={!items.length} testID="start-test" />
        </Card>
      )}

      {ended && pending && (
        <Card>
          <H level={3}>টেস্টের ফল ({bn(minutes)} মিনিট)</H>
          {result ? (
            <ResultStats wpm={Number(result.words_per_minute)} cpm={Number(result.characters_per_minute)}
                         accuracy={Number(result.accuracy)} seconds={result.duration_seconds} mistakes={result.incorrect_characters} />
          ) : pending[2] === 0 ? (
            <T muted size={14}>কিছু টাইপ করা হয়নি, তাই ফল সংরক্ষণ হয়নি।</T>
          ) : saveError ? (
            <View style={{ gap: 6 }}>
              <T size={14} style={{ color: t.danger }}>ফল সংরক্ষণ হয়নি: {saveError}</T>
              <Button title="আবার চেষ্টা" variant="outline" onPress={() => void save(pending)} />
            </View>
          ) : (
            <T muted size={14}>ফল সংরক্ষণ হচ্ছে…</T>
          )}
        </Card>
      )}

      {running && (
        <Card>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
            <T bold size={26} style={{ color: startedAt && left <= 10 ? t.danger : t.text }} testID="clock">⏱ {clock(left)}</T>
            <T muted size={13} style={{ flex: 1 }}>
              {startedAt ? `${bn(liveWpm.toFixed(0))} শব্দ/মিনিট · ভুল ${bn(mistakes)}` : "প্রথম অক্ষর চাপলেই ঘড়ি চলবে।"}
            </T>
          </View>
          {hasError && <T size={14} style={{ color: t.danger }}>ভুল অক্ষর — মুছে ঠিক করুন।</T>}
          <TargetText words={words.slice(from, from + 14)} size={26} />
          <TypingBox value={raw} onChange={onChange} ownKeyboard={settings.ownKeyboard} hint={nextChar} />
          <SettingSwitch label="অক্ষরের নাম শোনান" value={settings.letterSound} onChange={(v) => set({ letterSound: v })} />
          <SettingSwitch label="অ্যাপের আরবি কিবোর্ড" value={settings.ownKeyboard} onChange={(v) => set({ ownKeyboard: v })} />
          <Button title="এখনই শেষ করুন" variant="outline" disabled={!startedAt} onPress={() => startedAt && finish(Date.now(), startedAt)} testID="stop-test" />
        </Card>
      )}

      {stats && (
        <Card>
          <H level={3}>আপনার টেস্টের হিসাব</H>
          <Tiles items={[
            [stats.best_test_wpm == null ? "—" : bn(Number(stats.best_test_wpm).toFixed(1)), "সেরা গতি", "শব্দ/মিনিট"],
            [stats.best_test_accuracy == null ? "—" : `${bn(Number(stats.best_test_accuracy).toFixed(0))}%`, "সেরা নির্ভুলতা"],
            [stats.recent_test_wpm == null ? "—" : bn(Number(stats.recent_test_wpm).toFixed(1)), "শেষ ১০ টেস্টের গড়"],
            [bn(stats.tests_taken), "মোট টেস্ট"],
          ]} />
          <T muted size={12}>গতি = প্রতি মিনিটে সঠিক অক্ষর ÷ ৫ (৫টি অক্ষর = ১ শব্দ)।</T>
          <DifficultLetters letters={stats.difficult_letters} />
          {stats.recent_tests.map((r) => (
            <T key={r.id} size={13}>
              {bn(new Date(r.completed_at).toLocaleDateString("en-GB"))} · {bn(r.test_minutes ?? 0)} মি. ·{" "}
              {bn(Number(r.words_per_minute).toFixed(1))} শব্দ/মিনিট · {bn(Number(r.accuracy).toFixed(0))}%
            </T>
          ))}
        </Card>
      )}
    </Screen>
  );
}
