import { Stack, router, useLocalSearchParams } from "expo-router";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { View } from "react-native";

import { ResultStats, SettingSwitch, TargetText, TypingBox, bn, useTypingSettings } from "@/components/typing";
import { Button, Card, ErrorView, H, Loading, Screen, T, useTheme } from "@/components/ui";
import { errorText, post } from "@/lib/api";
import type { components } from "@/lib/api-schema";
import { playSound, preloadSounds, stopSounds } from "@/lib/letter-sound";
import {
  classify, compareUnits, lessonUnits, lessonWords, newMistakes, tallyLetters, type LetterTally,
} from "@/lib/typing";
import { useApi } from "@/lib/use-api";

type Lesson = components["schemas"]["TypingLesson"];
type Letter = components["schemas"]["ArabicLetter"];
type Session = components["schemas"]["TypingSession"];

/** One typing lesson: type the target; speed, accuracy and the letters that went wrong are saved at the end. */
export default function TypingLessonScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const t = useTheme();
  const { data: lesson, error, isLoading, mutate } = useApi<Lesson>(`typing/lessons/${id}/`);
  const { data: all } = useApi<Lesson[]>("typing/lessons/");
  const { data: letters } = useApi<Letter[]>("typing/letters/");
  const [settings, set] = useTypingSettings();
  const [raw, setRaw] = useState("");
  const [typed, setTyped] = useState("");
  const [mistakes, setMistakes] = useState(0);
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [result, setResult] = useState<Session | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const prevRaw = useRef("");
  const tally = useRef<Record<string, LetterTally>>({});
  const saving = useRef(false);

  const strict = lesson?.strict ?? false;
  const target = useMemo(() => lessonUnits(lesson?.target_text ?? "", strict), [lesson, strict]);
  const byChar = useMemo(() => new Map((letters ?? []).map((l) => [l.character, l])), [letters]);
  const next = useMemo(() => {
    const ids = (all ?? []).filter((l) => l.target_text).map((l) => l.id);
    const at = ids.indexOf(Number(id));
    return at >= 0 && at < ids.length - 1 ? ids[at + 1] : null;
  }, [all, id]);

  useEffect(() => { preloadSounds((letters ?? []).map((l) => l.audio_url)); }, [letters]);
  useEffect(() => () => stopSounds(), []);

  const reset = () => {
    setRaw(""); setTyped(""); setMistakes(0); setStartedAt(null); setResult(null); setSaveError(null);
    prevRaw.current = ""; tally.current = {}; saving.current = false;
  };

  const finish = useCallback(async (errors: number, since: number) => {
    if (!lesson || saving.current) return;
    saving.current = true;
    setSaveError(null);
    try {
      const saved = await post<Session>("typing/sessions/", {
        mode: "lesson", lesson: lesson.id, started_at: new Date(since).toISOString(),
        duration_seconds: Math.max(1, Math.round((Date.now() - since) / 1000)),
        total_characters: target.length, correct_characters: target.length, incorrect_characters: errors,
        finished: true, letters: tally.current,
      });
      setResult(saved);
      void mutate();
    } catch (e) {
      setSaveError(errorText(e));
      saving.current = false;
    }
  }, [lesson, target, mutate]);

  const onChange = (value: string) => {
    if (result) return;
    const ev = classify(prevRaw.current, value);
    prevRaw.current = value;
    setRaw(value);
    const units = lessonUnits(value, strict, true);
    const errors = mistakes + newMistakes(target, typed, units);
    tallyLetters(tally.current, target, typed, units);
    setMistakes(errors);
    setTyped(units);
    const since = startedAt ?? Date.now();
    if (!startedAt && units) setStartedAt(since);
    if (ev.type === "letter" && settings.letterSound) playSound(byChar.get(ev.char)?.audio_url);
    if (target && units.trimEnd() === target) void finish(errors, since);
  };

  if (isLoading) return <Loading />;
  if (error || !lesson) return <ErrorView message={error?.messageBn ?? "লোড করা যায়নি।"} onRetry={() => void mutate()} />;

  const states = compareUnits(target, typed);
  const hasError = states.slice(0, typed.length).includes("wrong");
  const nextChar = !hasError && typed.length < target.length ? target[typed.length] : null;
  const hintLetter = nextChar && nextChar !== " " ? byChar.get(nextChar) : null;
  const correct = states.filter((s) => s === "correct").length;

  return (
    <Screen>
      <Stack.Screen options={{ title: lesson.title_bn }} />
      <Card>
        <T muted size={13}>স্তর {bn(lesson.level)}: {lesson.level_label}</T>
        <TargetText words={lessonWords(lesson.target_text, strict, typed)} />
        {!!lesson.bengali_pronunciation && <T size={14}>উচ্চারণ: {lesson.bengali_pronunciation}</T>}
        {!!lesson.bengali_meaning && <T muted size={14}>অর্থ: {lesson.bengali_meaning}</T>}
        {lesson.audio_url && (
          <Button title="🔊 পুরোটা শুনুন (শুদ্ধ আরবি কণ্ঠ)" variant="outline" onPress={() => playSound(lesson.audio_url)} testID="play-lesson" />
        )}
        {!!lesson.instructions_bn && <T muted size={13}>{lesson.instructions_bn}</T>}
      </Card>

      {result ? (
        <Card>
          <H level={3}>{Number(result.accuracy) >= 90 ? "অভিনন্দন! পাঠটি শেষ হয়েছে ✅" : "পাঠ শেষ — ৯০% নির্ভুল হলে ✅ পাবেন"}</H>
          <ResultStats wpm={Number(result.words_per_minute)} cpm={Number(result.characters_per_minute)}
                       accuracy={Number(result.accuracy)} seconds={result.duration_seconds} mistakes={result.incorrect_characters} />
          <Button title="আবার করুন" variant="outline" onPress={reset} testID="again" />
          {next && <Button title="পরের পাঠ" onPress={() => router.replace(`/typing/lesson/${next}`)} testID="next-lesson" />}
        </Card>
      ) : (
        <Card>
          {hasError ? (
            <T size={14} style={{ color: t.danger }}>ভুল অক্ষর আছে — মুছে ঠিক করুন।</T>
          ) : nextChar ? (
            <T size={14} testID="next-char">
              পরের অক্ষর: <T bold size={22}>{nextChar === " " ? "স্পেস" : nextChar}</T>
              {hintLetter ? `  (${hintLetter.bengali_pronunciation})` : ""}
            </T>
          ) : null}
          {startedAt !== null && (
            <T muted size={13}>সঠিক {bn(correct)} / {bn(target.length)} · ভুল {bn(mistakes)}</T>
          )}
          <TypingBox value={raw} onChange={onChange} ownKeyboard={settings.ownKeyboard} hint={nextChar} />
          {saveError && (
            <View style={{ gap: 6 }}>
              <T size={14} style={{ color: t.danger }}>ফল সংরক্ষণ হয়নি: {saveError}</T>
              <Button title="আবার চেষ্টা" variant="outline" onPress={() => void finish(mistakes, startedAt ?? Date.now())} />
            </View>
          )}
          <SettingSwitch label="অক্ষরের নাম শোনান" value={settings.letterSound} onChange={(v) => set({ letterSound: v })} />
          <SettingSwitch label="অ্যাপের আরবি কিবোর্ড (ফোনে আরবি কিবোর্ড না থাকলে)" value={settings.ownKeyboard}
                         onChange={(v) => set({ ownKeyboard: v })} testID="own-keyboard" />
          <Button title="নতুন করে শুরু" variant="outline" onPress={reset} />
        </Card>
      )}
    </Screen>
  );
}
