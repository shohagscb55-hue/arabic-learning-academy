import { act, fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import { createAudioPlayer } from "expo-audio";
import type { ReactNode } from "react";
import { SWRConfig } from "swr";

import FreeTypingScreen from "@/app/typing/free";
import TypingHome from "@/app/typing/index";
import TypingLessonScreen from "@/app/typing/lesson/[id]";
import * as api from "@/lib/api";
import { releaseSounds } from "@/lib/letter-sound";

// Node's file reading, without adding @types/node to the app (tests run in Node).
declare const __dirname: string;
const { readFileSync } = jest.requireActual("fs") as { readFileSync: (path: string, enc: "utf8") => string };

jest.mock("expo-router", () => {
  const { useEffect } = jest.requireActual("react");
  return {
    router: { push: jest.fn(), replace: jest.fn(), back: jest.fn() },
    useLocalSearchParams: () => ({ id: "15" }),
    useFocusEffect: (cb: () => void) => useEffect(cb, [cb]),
    Stack: { Screen: () => null },
  };
});

const letter = (character: string, bn: string, kind = "letter") => ({
  character, kind, order: 0, letter_name_ar: character, bengali_pronunciation: bn, transliteration: "", sound_bn: bn,
  sound_note_bn: "", is_difficult: false, syllables_text: "", example_ar: "", example_bn: "", example_meaning_bn: "",
  audio_url: kind === "diacritic" ? null : `/media/audio/letters/${character.charCodeAt(0)}.wav`,
  syllables_audio_url: null, example_audio_url: null, audio_source: "",
});
const LETTERS = [letter("ب", "বা"), letter("ا", "আলিফ"), letter("ي", "ইয়া"), letter("ت", "তা"), letter("َ", "যবর", "diacritic")];
const LESSON = {
  id: 15, level: 4, level_label: "তিন অক্ষরের শব্দ", order: 1, title_bn: "তিন অক্ষরের শব্দ ১", target_text: "بَاب بَيْت",
  bengali_pronunciation: "বাব — বাইত", bengali_meaning: "দরজা — ঘর", instructions_bn: "", strict: false,
  audio_url: "/media/audio/typing/typing-lesson-15.wav", progress: null,
};
const STATS = {
  tests_taken: 0, best_test_wpm: null, best_test_accuracy: null, recent_test_wpm: null, recent_test_accuracy: null,
  sessions: 3, practice_minutes: 4, lessons_completed: 1, lessons_total: 37, recent_tests: [], daily: [], levels: [],
  difficult_letters: [{ character: "ق", name_bn: "ক্বাফ", attempts: 6, mistakes: 3, error_rate: "50.0", typed_instead: ["ك"] }],
};
const DATA: Record<string, unknown> = {
  "typing/letters/": LETTERS, "typing/lessons/": [LESSON], "typing/lessons/15/": LESSON, "typing/stats/": STATS,
};

const wrap = ({ children }: { children: ReactNode }) => (
  <SWRConfig value={{ provider: () => new Map(), dedupingInterval: 0 }}>{children}</SWRConfig>
);

beforeEach(() => {
  jest.spyOn(api, "get").mockImplementation(async (path: string) => ({ data: DATA[path] as never, offline: false }));
  releaseSounds(); // every test starts without cached audio players
  (createAudioPlayer as jest.Mock).mockClear();
});
afterEach(() => jest.restoreAllMocks());

it("uses exactly the same typing rules as the website", () => {
  const web = readFileSync(`${__dirname}/../../web/src/lib/typing.ts`, "utf8");
  const mobile = readFileSync(`${__dirname}/../src/lib/typing.ts`, "utf8");
  expect(mobile).toBe(web);
});

it("typing home lists the lessons and the letters that go wrong most", async () => {
  await render(<TypingHome />, { wrapper: wrap });
  await waitFor(() => expect(screen.getByText("তিন অক্ষরের শব্দ ১")).toBeTruthy(), { timeout: 5000 });
  expect(screen.getByText("ক্বাফ — ৫০% ভুল")).toBeTruthy();
  expect(screen.getByText("ভুল করে লেখেন: ك")).toBeTruthy();
});

it("a lesson is typed letter by letter, mistakes are counted per letter and the result is saved", async () => {
  const post = jest.spyOn(api, "post").mockResolvedValue({
    id: 1, mode: "lesson", lesson: 15, started_at: null, completed_at: "2026-12-16T10:00:00Z", duration_seconds: 20,
    total_characters: 7, correct_characters: 7, incorrect_characters: 1, words_per_minute: "4.2",
    characters_per_minute: "21.0", accuracy: "87.5", finished: true, test_minutes: null,
  });
  await render(<TypingLessonScreen />, { wrapper: wrap });
  await waitFor(() => expect(screen.getByTestId("typing-input")).toBeTruthy(), { timeout: 5000 });
  const input = screen.getByTestId("typing-input");
  const steps = ["ب", "بت", "ب", "با", "باب", "باب ", "باب ب", "باب بي", "باب بيت"]; // one wrong ت, fixed
  for (const s of steps) await act(async () => { fireEvent.changeText(input, s); });
  await waitFor(() => expect(post).toHaveBeenCalled());
  const [path, body] = post.mock.calls[0] as [string, Record<string, unknown>];
  expect(path).toBe("typing/sessions/");
  expect(body).toMatchObject({ mode: "lesson", lesson: 15, total_characters: 7, correct_characters: 7, incorrect_characters: 1, finished: true });
  expect((body.letters as Record<string, { mistakes: number; typed_instead: object }>)["ا"])
    .toEqual({ attempts: 2, mistakes: 1, typed_instead: { "ت": 1 } });
  await waitFor(() => expect(screen.getByTestId("result-stats")).toBeTruthy(), { timeout: 5000 });
  expect(createAudioPlayer).toHaveBeenCalled(); // letter names were played
});

it("the app's own Arabic keyboard types into the lesson", async () => {
  await render(<TypingLessonScreen />, { wrapper: wrap });
  await waitFor(() => expect(screen.getByTestId("own-keyboard")).toBeTruthy(), { timeout: 5000 });
  await act(async () => { fireEvent(screen.getByTestId("own-keyboard"), "valueChange", true); });
  expect(screen.getByTestId("arabic-keyboard")).toBeTruthy();
  await act(async () => { fireEvent.press(screen.getByLabelText("ب")); });
  expect(screen.getByTestId("typing-input").props.value).toBe("ب");
});

it("free typing names a letter but never speaks a diacritic", async () => {
  await render(<FreeTypingScreen />, { wrapper: wrap });
  await waitFor(() => expect(screen.getByTestId("typing-input")).toBeTruthy(), { timeout: 5000 });
  const input = screen.getByTestId("typing-input");
  await act(async () => { fireEvent.changeText(input, "ب"); });
  expect(screen.getByText("বা")).toBeTruthy();
  const plays = (createAudioPlayer as jest.Mock).mock.results.map((r) => r.value.play as jest.Mock);
  const played = plays.reduce((n, p) => n + p.mock.calls.length, 0);
  expect(played).toBe(1);
  await act(async () => { fireEvent.changeText(input, "بَ"); });
  expect(screen.getByText("যবর")).toBeTruthy();
  const after = (createAudioPlayer as jest.Mock).mock.results.reduce((n, r) => n + (r.value.play as jest.Mock).mock.calls.length, 0);
  expect(after).toBe(1);
});
