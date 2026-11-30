import { useState } from "react";
import { Pressable, TextInput, View } from "react-native";

import { errorText, post } from "@/lib/api";
import type { GradeResult, Question } from "@/lib/types";

import { Arabic, Button, Card, ListenButton, T, useTheme } from "./ui";

const HAS_ARABIC = /[؀-ۿ]/;
type Answer = { answer_id?: number; response_text?: string };

function AnswerInput({ q, value, onChange, disabled }: { q: Question; value: Answer; onChange: (a: Answer) => void; disabled: boolean }) {
  const t = useTheme();
  if (q.answer_mode === "choice") {
    return (
      <View style={{ gap: 8 }} accessibilityRole="radiogroup">
        {q.options.map((o) => {
          const selected = value.answer_id === o.id;
          return (
            <Pressable key={o.id} testID={`option-${o.id}`} accessibilityRole="radio" accessibilityState={{ selected, disabled }}
                       disabled={disabled} onPress={() => onChange({ answer_id: o.id })}
                       style={{ borderWidth: 2, borderRadius: 12, padding: 12, minHeight: 52, justifyContent: "center",
                                borderColor: selected ? t.accent : t.border, backgroundColor: selected ? t.accentSoft : t.card }}>
              {HAS_ARABIC.test(o.text) ? <Arabic size={24}>{o.text}</Arabic> : <T>{o.text}</T>}
            </Pressable>
          );
        })}
      </View>
    );
  }
  if (q.answer_mode === "tokens") {
    const chosen = value.response_text ? value.response_text.split(" ") : [];
    const remaining = [...q.tokens];
    chosen.forEach((c) => { const i = remaining.indexOf(c); if (i >= 0) remaining.splice(i, 1); });
    return (
      <View style={{ gap: 8 }}>
        <View style={{ minHeight: 52, borderWidth: 1, borderStyle: "dashed", borderColor: t.border, borderRadius: 12, padding: 8,
                       flexDirection: "row-reverse", flexWrap: "wrap", gap: 6 }}>
          {chosen.map((c, i) => (
            <Pressable key={`${c}-${i}`} disabled={disabled}
                       onPress={() => onChange({ response_text: chosen.filter((_, j) => j !== i).join(" ") })}
                       style={{ backgroundColor: t.accentSoft, borderRadius: 8, paddingHorizontal: 10, paddingVertical: 4 }}>
              <Arabic size={20}>{c}</Arabic>
            </Pressable>
          ))}
        </View>
        <View style={{ flexDirection: "row-reverse", flexWrap: "wrap", gap: 6 }}>
          {remaining.map((c, i) => (
            <Pressable key={`${c}-${i}`} disabled={disabled} onPress={() => onChange({ response_text: [...chosen, c].join(" ") })}
                       style={{ borderWidth: 1, borderColor: t.border, borderRadius: 8, paddingHorizontal: 10, paddingVertical: 4 }}>
              <Arabic size={20}>{c}</Arabic>
            </Pressable>
          ))}
        </View>
      </View>
    );
  }
  return (
    <TextInput testID="answer-input" editable={!disabled} value={value.response_text ?? ""}
               onChangeText={(text) => onChange({ response_text: text })} placeholder="উত্তর লিখুন"
               placeholderTextColor={t.muted}
               style={{ borderWidth: 1, borderColor: t.border, borderRadius: 12, padding: 12, fontSize: 20, color: t.text,
                        backgroundColor: t.card, textAlign: "right" }} />
  );
}

/** One question at a time, graded by the server with Bengali feedback. */
export function QuestionRunner({ questions, onDone }: { questions: Question[]; onDone?: (correct: number) => void }) {
  const t = useTheme();
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState<Answer>({});
  const [result, setResult] = useState<GradeResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [correct, setCorrect] = useState(0);
  const q = questions[index];
  if (!q) return null;
  const answered = answer.answer_id != null || !!answer.response_text?.trim();

  async function check() {
    setBusy(true);
    setError(null);
    try {
      const r = await post<GradeResult>(`exercises/questions/${q.id}/check/`, answer);
      setResult(r);
      if (r.is_correct) setCorrect((c) => c + 1);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  function next() {
    if (index + 1 < questions.length) {
      setIndex(index + 1);
      setAnswer({});
      setResult(null);
    } else {
      onDone?.(correct);
    }
  }

  return (
    <Card>
      <T muted size={13}>প্রশ্ন {index + 1} / {questions.length}</T>
      <T bold size={18}>{q.prompt_bn}</T>
      {!!q.arabic_text && <Arabic size={30}>{q.arabic_text}</Arabic>}
      {!!q.audio_text && <ListenButton text={q.audio_text} label="🔊 শুনুন" />}
      <AnswerInput q={q} value={answer} onChange={setAnswer} disabled={!!result} />
      {error && <T style={{ color: t.danger }}>{error}</T>}
      {result && (
        <View testID="feedback" style={{ borderRadius: 12, padding: 12, backgroundColor: result.is_correct ? t.accentSoft : t.warnSoft, gap: 4 }}>
          <T bold>{result.is_correct ? "✅ সঠিক!" : result.near_miss ? "🙂 প্রায় হয়েছে" : "❌ সঠিক হয়নি"}</T>
          {!!result.feedback_bn && <T>{result.feedback_bn}</T>}
          {!!result.explanation_bn && <T muted>{result.explanation_bn}</T>}
          {!result.is_correct && result.correct_answers.length > 0 && <Arabic size={22}>{result.correct_answers.join(" / ")}</Arabic>}
        </View>
      )}
      {result ? (
        <Button title={index + 1 < questions.length ? "পরের প্রশ্ন" : "শেষ করুন"} onPress={next} testID="next" />
      ) : (
        <Button title={busy ? "যাচাই হচ্ছে…" : "উত্তর যাচাই করুন"} onPress={check} disabled={!answered || busy} testID="check" />
      )}
    </Card>
  );
}
