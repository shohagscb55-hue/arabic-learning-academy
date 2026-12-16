import { useEffect, useMemo, useRef, useState } from "react";
import { Text, View } from "react-native";

import { SettingSwitch, TypingBox, bn, useTypingSettings } from "@/components/typing";
import { Arabic, Button, Card, ErrorView, H, Loading, Screen, T, explainMissingVoice, useTheme } from "@/components/ui";
import { request } from "@/lib/api";
import type { components } from "@/lib/api-schema";
import { playArabic } from "@/lib/audio";
import { playSound, preloadSounds, stopSounds } from "@/lib/letter-sound";
import { arabicWords, classify, countLetters, wordAt } from "@/lib/typing";
import { useApi } from "@/lib/use-api";

type Letter = components["schemas"]["ArabicLetter"];
type Lookup = components["schemas"]["TypingWordLookup"];

const WORD_DELAY_MS = 400; // a finished word is pronounced after this pause, never on every key

/** Free Arabic typing: each letter is named as it is typed; a finished word shows its meaning and is spoken. */
export default function FreeTypingScreen() {
  const t = useTheme();
  const { data: letters, error, isLoading, mutate } = useApi<Letter[]>("typing/letters/");
  const [settings, set] = useTypingSettings();
  const [text, setText] = useState("");
  const [letter, setLetter] = useState<Letter | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [word, setWord] = useState<{ word: string; lookup: Lookup | null; source: string } | null>(null);
  const [wordSound, setWordSound] = useState(true);
  const prev = useRef("");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const byChar = useMemo(() => new Map((letters ?? []).map((l) => [l.character, l])), [letters]);

  useEffect(() => { preloadSounds((letters ?? []).map((l) => l.audio_url)); }, [letters]);
  useEffect(() => () => { stopSounds(); if (timer.current) clearTimeout(timer.current); }, []);

  const speakWord = async (w: string, lookup: Lookup | null) => {
    const match = lookup?.match;
    if (match?.audio_url) {
      playSound(match.audio_url);
      return "রেকর্ড করা উচ্চারণ";
    }
    const r = await playArabic(match?.exact ? match.arabic : w);
    if (r === "no-voice") {
      explainMissingVoice();
      return "ফোনে আরবি কণ্ঠ নেই";
    }
    return "ফোনের কণ্ঠ";
  };

  const finishedWord = (w: string) => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      let lookup: Lookup | null = null;
      try {
        lookup = await request<Lookup>(`typing/words/lookup/?q=${encodeURIComponent(w)}`);
      } catch {
        /* offline: the word is still spoken by the phone */
      }
      const source = wordSound ? await speakWord(w, lookup) : "";
      setWord({ word: w, lookup, source });
    }, WORD_DELAY_MS);
  };

  const onChange = (value: string) => {
    const ev = classify(prev.current, value);
    prev.current = value;
    setText(value);
    if (ev.type !== "space" && timer.current) clearTimeout(timer.current); // still typing: no word sound yet
    if (ev.type === "letter") {
      const l = byChar.get(ev.char) ?? null;
      setLetter(l);
      setNote(null);
      if (l && settings.letterSound) playSound(l.audio_url);
    } else if (ev.type === "diacritic") {
      setLetter(byChar.get(ev.char) ?? null); // shown, never spoken as a letter
    } else if (ev.type === "paste") {
      setNote(`${bn(countLetters(ev.text))}টি অক্ষর একসাথে বসানো হয়েছে — একে একে অক্ষরের নাম বাজবে না।`);
    } else if (ev.type === "space") {
      const w = wordAt(value, Math.max(0, value.length - 1)).word;
      if (/[ء-ي]/.test(w)) finishedWord(w);
    } else if (ev.type === "other" && /[A-Za-z]/.test(ev.text)) {
      setNote("ইংরেজি অক্ষর লেখা হচ্ছে। ফোনের কিবোর্ডে 🌐 চেপে আরবি বেছে নিন, অথবা নিচে \"অ্যাপের আরবি কিবোর্ড\" চালু করুন।");
    }
  };

  if (isLoading) return <Loading />;
  if (error || !letters) return <ErrorView message={error?.messageBn ?? "লোড করা যায়নি।"} onRetry={() => void mutate()} />;

  const isMark = letter?.kind === "diacritic";
  const match = word?.lookup?.match;

  return (
    <Screen>
      <Card>
        {letter ? (
          <View style={{ flexDirection: "row", gap: 14, alignItems: "center" }} testID="letter-panel">
            <View style={{ width: 76, height: 76, borderRadius: 16, borderWidth: 1, borderColor: t.border, alignItems: "center", justifyContent: "center" }}>
              <Text style={{ fontSize: 46, color: t.text }}>{isMark ? `◌${letter.character}` : letter.character}</Text>
            </View>
            <View style={{ flex: 1 }}>
              <Arabic size={24}>{letter.letter_name_ar}</Arabic>
              <T bold size={18}>{letter.bengali_pronunciation}</T>
              <T muted size={13}>{isMark ? `কাজ: ${letter.sound_bn}` : `আওয়াজ: ${letter.sound_bn}`}</T>
            </View>
          </View>
        ) : (
          <T muted size={14}>একটি আরবি অক্ষর লিখুন — এখানে অক্ষরটি, তার নাম আর উচ্চারণ দেখাবে।</T>
        )}
        {letter && !isMark && (
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
            <Button title="🔊 নাম" variant="outline" onPress={() => playSound(letter.audio_url)} disabled={!letter.audio_url} />
            {!!letter.syllables_text && (
              <Button title={`🔊 আসল আওয়াজ ${letter.syllables_text}`} variant="outline" onPress={() => playSound(letter.syllables_audio_url)}
                      disabled={!letter.syllables_audio_url} />
            )}
            {!!letter.example_ar && (
              <Button title={`🔊 ${letter.example_ar} = ${letter.example_meaning_bn}`} variant="outline" onPress={() => playSound(letter.example_audio_url)}
                      disabled={!letter.example_audio_url} />
            )}
          </View>
        )}
        {isMark && <T muted size={13}>এটি হরকত — নিজে কোনো অক্ষর নয়, তাই আলাদা শব্দ বাজে না।</T>}
        {letter?.is_difficult && !!letter.sound_note_bn && (
          <T size={13} style={{ backgroundColor: t.warnSoft, padding: 8, borderRadius: 8 }}>কঠিন আওয়াজ: {letter.sound_note_bn}</T>
        )}
        {note && <T size={13} style={{ color: t.danger }}>{note}</T>}
      </Card>

      <Card>
        <TypingBox value={text} onChange={onChange} ownKeyboard={settings.ownKeyboard} />
        <T muted size={13}>শব্দ: {bn(arabicWords(text).length)} · অক্ষর: {bn(countLetters(text))} — শব্দ শেষে স্পেস দিলে তার অর্থ দেখাবে।</T>
        <Button title="সব মুছুন" variant="outline" onPress={() => { prev.current = ""; setText(""); setLetter(null); setWord(null); }} />
      </Card>

      {word && (
        <Card>
          <H level={3}>শেষ লেখা শব্দ</H>
          <Arabic size={30}>{match?.arabic ?? word.word}</Arabic>
          {match ? (
            <>
              <T bold>{match.pronunciation_bn}</T>
              <T muted>অর্থ: {match.meaning_bn}</T>
              {!match.exact && <T muted size={12}>(আপনার লেখার কাছাকাছি শব্দ — বানান মিলিয়ে নিন)</T>}
            </>
          ) : (
            <T muted size={14}>এই শব্দটি আমাদের শব্দতালিকায় নেই।</T>
          )}
          {!!word.source && <T muted size={12}>উচ্চারণ: {word.source}</T>}
          <Button title="🔊 আবার শুনুন" variant="outline" onPress={() => void speakWord(word.word, word.lookup)} />
        </Card>
      )}

      <Card>
        <SettingSwitch label="অক্ষরের নাম শোনান" value={settings.letterSound} onChange={(v) => set({ letterSound: v })} />
        <SettingSwitch label="শব্দ শেষ হলে উচ্চারণ" value={wordSound} onChange={setWordSound} />
        <SettingSwitch label="অ্যাপের আরবি কিবোর্ড (ফোনে আরবি কিবোর্ড না থাকলে)" value={settings.ownKeyboard}
                       onChange={(v) => set({ ownKeyboard: v })} />
        <T muted size={12}>
          ফোনে আরবি কিবোর্ড চালু করতে: Gboard → ⚙️ Settings → Languages → Add keyboard → العربية। তারপর 🌐 চেপে ভাষা বদলান।
        </T>
      </Card>
    </Screen>
  );
}
