/** Shared pieces of the typing screens: settings, the on-screen Arabic keyboard, the text box, results. */
import AsyncStorage from "@react-native-async-storage/async-storage";
import { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Switch, Text, TextInput, View } from "react-native";

import { T, useTheme } from "@/components/ui";
import type { components } from "@/lib/api-schema";
import { KEY_ROWS, keyForChar, keyLabel, type WordState } from "@/lib/typing";

type Stats = components["schemas"]["TypingStats"];

export const bn = (n: number | string) => String(n).replace(/\d/g, (d) => "০১২৩৪৫৬৭৮৯"[Number(d)]);

// ------------------------------------------------------------------------------------------ settings
export interface TypingSettings {
  letterSound: boolean;
  ownKeyboard: boolean;
}

const STORE = "typing-settings";

/** Letter sound and "use the app's Arabic keyboard", remembered on the phone. */
export function useTypingSettings(): [TypingSettings, (patch: Partial<TypingSettings>) => void] {
  const [s, setS] = useState<TypingSettings>({ letterSound: true, ownKeyboard: false });
  useEffect(() => {
    AsyncStorage.getItem(STORE)
      .then((raw) => raw && setS((old) => ({ ...old, ...(JSON.parse(raw) as Partial<TypingSettings>) })))
      .catch(() => undefined);
  }, []);
  const update = useCallback((patch: Partial<TypingSettings>) => {
    setS((old) => {
      const next = { ...old, ...patch };
      void AsyncStorage.setItem(STORE, JSON.stringify(next)).catch(() => undefined);
      return next;
    });
  }, []);
  return [s, update];
}

export function SettingSwitch({ label, value, onChange, testID }: {
  label: string; value: boolean; onChange: (v: boolean) => void; testID?: string;
}) {
  const t = useTheme();
  return (
    <View style={styles.row}>
      <T size={14} style={{ flex: 1 }}>{label}</T>
      <Switch value={value} onValueChange={onChange} trackColor={{ true: t.accent }} accessibilityLabel={label} testID={testID} />
    </View>
  );
}

// ------------------------------------------------------------------------------------------ keyboard
const show = (c: string) => (/^[ً-ْٰ]$/.test(c) ? `◌${c}` : c);

/**
 * The Windows "Arabic (101)" layout on screen, for phones without an Arabic keyboard. `hint` is the character to
 * type next (its key is marked).
 */
export function ArabicKeyboard({ onKey, onBackspace, hint }: {
  onKey: (chars: string) => void; onBackspace: () => void; hint?: string | null;
}) {
  const t = useTheme();
  const [shift, setShift] = useState(false);
  const hintKey = hint && hint !== " " ? keyForChar(hint) : null;
  const keyStyle = (marked: boolean) => [styles.key, { backgroundColor: t.card, borderColor: marked ? "#f59e0b" : t.border,
                                                       borderWidth: marked ? 2 : 1 }];
  return (
    <View style={[styles.keyboard, { backgroundColor: t.bg, borderColor: t.border }]} testID="arabic-keyboard">
      {[...KEY_ROWS.slice(1), KEY_ROWS[0]].map((row, i) => (
        <View key={i} style={styles.keyRow}>
          {row.map((k) => {
            const char = shift ? k.shift : k.base;
            return (
              <Pressable key={k.code} disabled={!char} accessibilityRole="button" accessibilityLabel={char ?? k.latin}
                         onPress={() => { if (char) { onKey(char); setShift(false); } }}
                         style={({ pressed }) => [...keyStyle(hintKey?.code === k.code), { opacity: !char ? 0.3 : pressed ? 0.6 : 1 }]}>
                <Text style={{ color: t.text, fontSize: 19 }}>{char ? show(char) : ""}</Text>
              </Pressable>
            );
          })}
        </View>
      ))}
      <View style={styles.keyRow}>
        <Pressable accessibilityRole="button" accessibilityLabel="Shift (হরকত)" onPress={() => setShift((v) => !v)}
                   style={[...keyStyle(!!hintKey?.shift && !shift), styles.wide, shift && { backgroundColor: t.accentSoft }]}>
          <Text style={{ color: t.text, fontSize: 13 }}>হরকত</Text>
        </Pressable>
        <Pressable accessibilityRole="button" accessibilityLabel="স্পেস" onPress={() => onKey(" ")}
                   style={[...keyStyle(hint === " "), { flex: 4, maxWidth: 220 }]}>
          <Text style={{ color: t.muted, fontSize: 13 }}>স্পেস</Text>
        </Pressable>
        <Pressable accessibilityRole="button" accessibilityLabel="মুছুন" onPress={onBackspace} style={[...keyStyle(false), styles.wide]}>
          <Text style={{ color: t.text, fontSize: 18 }}>⌫</Text>
        </Pressable>
      </View>
    </View>
  );
}

/**
 * The Arabic text box. With `ownKeyboard` the phone's keyboard stays closed and the on-screen Arabic keyboard types
 * at the end of the text.
 */
export function TypingBox({ value, onChange, ownKeyboard, hint, editable = true, placeholder = "এখানে আরবি লিখুন…" }: {
  value: string; onChange: (v: string) => void; ownKeyboard: boolean; hint?: string | null; editable?: boolean;
  placeholder?: string;
}) {
  const t = useTheme();
  return (
    <View style={{ gap: 8 }}>
      <TextInput
        testID="typing-input"
        value={value}
        onChangeText={onChange}
        editable={editable}
        showSoftInputOnFocus={!ownKeyboard}
        autoCorrect={false}
        autoComplete="off"
        autoCapitalize="none"
        spellCheck={false}
        multiline
        placeholder={placeholder}
        placeholderTextColor={t.muted}
        style={[styles.input, { color: t.text, borderColor: t.border, backgroundColor: t.card }]}
      />
      {ownKeyboard && editable && (
        <ArabicKeyboard hint={hint} onKey={(c) => onChange(value + c)} onBackspace={() => onChange(value.slice(0, -1))} />
      )}
    </View>
  );
}

// ------------------------------------------------------------------------------------------ target text
export function TargetText({ words, size = 28 }: { words: { text: string; state: WordState }[]; size?: number }) {
  const t = useTheme();
  const color: Record<WordState, object> = {
    correct: { color: t.accent },
    wrong: { color: t.danger, textDecorationLine: "underline" },
    current: { color: t.text, backgroundColor: t.warnSoft },
    pending: { color: t.muted },
  };
  return (
    <Text testID="target-text" accessibilityLanguage="ar"
          style={{ fontSize: size, lineHeight: size * 1.8, writingDirection: "rtl", textAlign: "right" }}>
      {words.map((w, i) => <Text key={i} style={color[w.state]}>{w.text}{" "}</Text>)}
    </Text>
  );
}

// ------------------------------------------------------------------------------------------ results
export function ResultStats({ wpm, cpm, accuracy, seconds, mistakes }: {
  wpm: number; cpm: number; accuracy: number; seconds: number; mistakes: number;
}) {
  const items: [string, string, string][] = [
    [bn(wpm.toFixed(1)), "শব্দ/মিনিট", "৫টি অক্ষর = ১ শব্দ"],
    [bn(cpm.toFixed(0)), "অক্ষর/মিনিট", "সঠিক অক্ষর"],
    [`${bn(accuracy.toFixed(1))}%`, "নির্ভুলতা", `ভুল চাপ: ${bn(mistakes)}`],
    [`${bn(Math.floor(seconds / 60))}:${bn(String(seconds % 60).padStart(2, "0"))}`, "সময়", "মিনিট:সেকেন্ড"],
  ];
  return <Tiles items={items} testID="result-stats" />;
}

export function Tiles({ items, testID }: { items: [string, string, string?][]; testID?: string }) {
  const t = useTheme();
  return (
    <View style={styles.tiles} testID={testID}>
      {items.map(([value, label, note]) => (
        <View key={label} style={[styles.tile, { backgroundColor: t.bg, borderColor: t.border }]}>
          <T bold size={22}>{value}</T>
          <T size={13}>{label}</T>
          {note ? <T muted size={11}>{note}</T> : null}
        </View>
      ))}
    </View>
  );
}

export function DifficultLetters({ letters }: { letters: Stats["difficult_letters"] }) {
  const t = useTheme();
  if (!letters.length) {
    return (
      <T muted size={13}>
        এখনো যথেষ্ট তথ্য নেই। কোনো অক্ষর অন্তত ৫ বার লেখার পর তাতে ২ বা বেশি ভুল হলে এখানে দেখাবে।
      </T>
    );
  }
  return (
    <View style={{ gap: 8 }} testID="difficult-letters">
      {letters.map((l) => {
        const key = keyLabel(l.character);
        return (
          <View key={l.character} style={[styles.row, { gap: 12 }]}>
            <View style={[styles.letterBox, { backgroundColor: t.warnSoft }]}>
              <Text style={{ fontSize: 30, color: t.danger }}>{l.character}</Text>
            </View>
            <View style={{ flex: 1 }}>
              <T bold size={14}>{l.name_bn} — {bn(Number(l.error_rate).toFixed(0))}% ভুল</T>
              <T muted size={12}>{bn(l.attempts)} বারের মধ্যে {bn(l.mistakes)} বার ভুল</T>
              {l.typed_instead.length > 0 && (
                <T muted size={12}>ভুল করে লেখেন: {l.typed_instead.map((c) => (c === " " ? "স্পেস" : c)).join("  ")}</T>
              )}
              {key && <T muted size={12}>কম্পিউটার কিবোর্ডে: {key}</T>}
            </View>
          </View>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: "row", alignItems: "center" },
  keyboard: { borderWidth: 1, borderRadius: 12, padding: 4, gap: 4 },
  keyRow: { flexDirection: "row", gap: 3, justifyContent: "center" },
  key: { flex: 1, maxWidth: 40, height: 44, borderRadius: 6, alignItems: "center", justifyContent: "center" },
  wide: { flex: 1.6, maxWidth: 80 },
  input: { minHeight: 70, borderWidth: 1, borderRadius: 12, padding: 10, fontSize: 24, textAlign: "right", writingDirection: "rtl" },
  tiles: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  tile: { flexBasis: "47%", flexGrow: 1, borderWidth: 1, borderRadius: 12, padding: 10, alignItems: "center" },
  letterBox: { width: 52, height: 52, borderRadius: 12, alignItems: "center", justifyContent: "center" },
});
