import { router } from "expo-router";
import { View } from "react-native";

import type { Expression, LessonBlock, Vocabulary } from "@/lib/types";

import { Markdown } from "./markdown";
import { Arabic, Button, Card, H, ListenButton, T, useTheme } from "./ui";

const REGION_BN: Record<string, string> = {
  najdi: "নজদি", hijazi: "হিজাজি", eastern: "পূর্বাঞ্চল", southern: "দক্ষিণাঞ্চল",
};

export function WordRow({ w }: { w: Vocabulary }) {
  return (
    <View style={{ flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 8 }}>
      <ListenButton text={w.arabic} audio={w.audio} />
      <View style={{ flex: 1 }}>
        <T bold>{w.meaning_bn}</T>
        <T muted size={14}>{w.pronunciation_bn}</T>
      </View>
      <Arabic size={24}>{w.arabic}</Arabic>
    </View>
  );
}

export function PhraseCard({ e }: { e: Expression }) {
  const t = useTheme();
  return (
    <Card>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
        <ListenButton text={e.arabic} audio={e.audio} />
        <View style={{ flex: 1 }}><Arabic size={26}>{e.arabic}</Arabic></View>
      </View>
      {e.region !== "general" && <T muted size={13}>📍 {REGION_BN[e.region] ?? e.region_label}</T>}
      <T muted size={14}>উচ্চারণ: {e.pronunciation_bn}</T>
      <T bold>{e.meaning_bn}</T>
      {(e.fusha_equivalent || e.saudi_equivalent) && (
        <View style={{ gap: 2 }}>
          {!!e.fusha_equivalent && <T size={14}>🔵 ফুসহা: <T size={14}>{e.fusha_equivalent}</T></T>}
          {!!e.saudi_equivalent && <T size={14}>🟢 সৌদি: <T size={14}>{e.saudi_equivalent}</T></T>}
        </View>
      )}
      {e.variants.length > 0 && (
        <View style={{ borderTopWidth: 1, borderColor: t.border, paddingTop: 6 }}>
          <T muted size={13}>অঞ্চলভেদে অন্য রূপ</T>
          {e.variants.map((v) => (
            <View key={v.id} style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
              <ListenButton text={v.arabic} audio={v.audio} />
              <T size={14}>{REGION_BN[v.region] ?? v.region_label} · {v.pronunciation_bn}</T>
              <View style={{ flex: 1 }}><Arabic size={20}>{v.arabic}</Arabic></View>
            </View>
          ))}
        </View>
      )}
      {!!e.example_arabic && (
        <View style={{ borderTopWidth: 1, borderColor: t.border, paddingTop: 6, gap: 2 }}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
            <ListenButton text={e.example_arabic} audio={e.audio} purpose="example" />
            <View style={{ flex: 1 }}><Arabic size={20}>{e.example_arabic}</Arabic></View>
          </View>
          {!!e.example_bn && <T muted size={14}>{e.example_bn}</T>}
        </View>
      )}
      {!!e.usage_note_bn && <T muted size={14}>💡 {e.usage_note_bn}</T>}
    </Card>
  );
}

/** One block of a lesson body. */
export function BlockView({ b, lessonId }: { b: LessonBlock; lessonId: number }) {
  const t = useTheme();
  switch (b.kind) {
    case "text":
    case "grammar":
      return (
        <Card style={b.kind === "grammar" ? { borderLeftWidth: 4, borderLeftColor: t.primary } : undefined}>
          {!!b.title && <H level={2}>{b.title}</H>}
          <Markdown>{b.body}</Markdown>
        </Card>
      );
    case "tip":
      return (
        <View style={{ backgroundColor: t.accentSoft, borderRadius: 14, padding: 12 }}>
          {!!b.title && <T bold>{b.title}</T>}
          <Markdown>{`💡 ${b.body}`}</Markdown>
        </View>
      );
    case "vocabulary":
      return (
        <Card>
          <H level={2}>{b.title || "নতুন শব্দ"}</H>
          {b.vocabulary.map((w) => <WordRow key={w.id} w={w} />)}
        </Card>
      );
    case "expressions":
      return (
        <View style={{ gap: 10 }}>
          <H level={2}>{b.title || "বাক্য ও অভিব্যক্তি"}</H>
          {b.expressions.map((e) => <PhraseCard key={e.id} e={e} />)}
        </View>
      );
    case "dialogue":
      if (!b.dialogue) return null;
      return (
        <Card>
          <H level={2}>{b.title || "কথোপকথন"}</H>
          {b.dialogue.lines.map((line) => (
            <View key={line.id} style={{ gap: 2, paddingVertical: 6 }}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                <ListenButton text={line.arabic} />
                <T muted size={13}>{line.speaker_bn}</T>
              </View>
              <Arabic size={22}>{line.arabic}</Arabic>
              <T muted size={14}>{line.pronunciation_bn}</T>
              <T>{line.meaning_bn}</T>
            </View>
          ))}
        </Card>
      );
    case "revision": {
      const lessons = b.review.filter((r) => r.words.length > 0);
      if (!lessons.length) return null;
      return (
        <Card>
          <H level={2}>{b.title || "রিভিশন"}</H>
          {lessons.map((r) => (
            <View key={r.id} style={{ gap: 2 }}>
              <T bold>{r.title}</T>
              {r.words.slice(0, 8).map((w) => <WordRow key={w.id} w={w} />)}
            </View>
          ))}
        </Card>
      );
    }
    case "exercise":
      if (!b.exercise || b.exercise.question_count === 0) return null;
      return (
        <Card>
          <H level={2}>{b.title || "অনুশীলন"}</H>
          <T muted>{b.exercise.question_count}টি প্রশ্ন · প্রতিটি উত্তরের সাথে সাথে বাংলায় ব্যাখ্যা</T>
          <Button title="অনুশীলন শুরু করুন" variant="accent" onPress={() => router.push(`/practice/${lessonId}`)} />
        </Card>
      );
    case "audio":
      return b.audio ? (
        <Card>
          <View style={{ flexDirection: "row", gap: 10, alignItems: "center" }}>
            <ListenButton text={b.title} audio={[b.audio]} />
            <T>{b.title}</T>
          </View>
        </Card>
      ) : null;
    default:
      return null;
  }
}
