import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";

import { QuestionRunner } from "@/components/question-runner";
import { BlockView } from "@/components/content";
import * as api from "@/lib/api";
import type { LessonBlock, Question } from "@/lib/types";

jest.mock("expo-router", () => ({ router: { push: jest.fn(), replace: jest.fn(), back: jest.fn() } }));

const choice: Question = {
  id: 1, kind: "mcq", kind_label: "MCQ", prompt_bn: "'এটা' (পুং)?", arabic_text: "", audio_text: "", topic: "t",
  skill: "grammar", difficulty: 1, points: 1, answer_mode: "choice", options: [{ id: 10, text: "هَذَا" }, { id: 11, text: "هَذِهِ" }], tokens: [],
};
const typed: Question = { ...choice, id: 2, kind: "bn_to_ar", prompt_bn: "আরবিতে লিখুন: বই", answer_mode: "text", options: [] };

describe("QuestionRunner", () => {
  it("checks an answer on the server and shows Bengali feedback", async () => {
    const post = jest.spyOn(api, "post").mockResolvedValueOnce({
      is_correct: false, feedback_bn: "এটা স্ত্রীবাচক", explanation_bn: "هَذَا পুরুষবাচক", correct_answers: ["هَذَا"], near_miss: false,
    });
    const done = jest.fn();
    await render(<QuestionRunner questions={[choice, typed]} onDone={done} />);
    expect(screen.getByTestId("check")).toBeDisabled();
    await fireEvent.press(screen.getByTestId("option-11"));
    await fireEvent.press(screen.getByTestId("check"));
    await waitFor(() => expect(screen.getByTestId("feedback")).toBeTruthy());
    expect(post).toHaveBeenCalledWith("exercises/questions/1/check/", { answer_id: 11 });
    expect(screen.getByText("❌ সঠিক হয়নি")).toBeTruthy();
    expect(screen.getByText("এটা স্ত্রীবাচক")).toBeTruthy();

    await fireEvent.press(screen.getByTestId("next"));
    expect(screen.getByText("আরবিতে লিখুন: বই")).toBeTruthy();
    post.mockResolvedValueOnce({ is_correct: true, feedback_bn: "", explanation_bn: "", correct_answers: [], near_miss: false });
    await fireEvent.changeText(screen.getByTestId("answer-input"), "كتاب");
    await fireEvent.press(screen.getByTestId("check"));
    await waitFor(() => expect(screen.getByText("✅ সঠিক!")).toBeTruthy());
    expect(post).toHaveBeenLastCalledWith("exercises/questions/2/check/", { response_text: "كتاب" });
    await fireEvent.press(screen.getByTestId("next"));
    expect(done).toHaveBeenCalledWith(1);
  });

  it("shows a Bengali message when offline", async () => {
    jest.spyOn(api, "post").mockRejectedValueOnce(new api.ApiError(0, null));
    await render(<QuestionRunner questions={[choice]} />);
    await fireEvent.press(screen.getByTestId("option-10"));
    await fireEvent.press(screen.getByTestId("check"));
    await waitFor(() => expect(screen.getByText(/ইন্টারনেট সংযোগ নেই/)).toBeTruthy());
  });
});

describe("BlockView", () => {
  const base = { id: 1, order: 0, title: "", body: "", body_language: "bn" as const, vocabulary: [], expressions: [],
                 dialogue: null, exercise: null, audio: null, review: [] };

  it("renders a grammar block with Arabic lines", async () => {
    const block = { ...base, kind: "grammar", title: "'এটা' বলা", body: "দুইটি শব্দ:\n\nهَذَا" } as LessonBlock;
    await render(<BlockView b={block} lessonId={5} />);
    expect(screen.getByText("'এটা' বলা")).toBeTruthy();
    expect(screen.getByText("هَذَا")).toBeTruthy();
  });

  it("exercise block opens practice for the lesson", async () => {
    const { router } = jest.requireMock("expo-router");
    const block = { ...base, kind: "exercise", exercise: { id: 3, title_bn: "অনুশীলন", kind: "practice", question_count: 12 } } as LessonBlock;
    await render(<BlockView b={block} lessonId={5} />);
    await fireEvent.press(screen.getByText("অনুশীলন শুরু করুন"));
    expect(router.push).toHaveBeenCalledWith("/practice/5");
  });

  it("hides a dialogue block whose dialogue is not published", async () => {
    const block = { ...base, kind: "dialogue", title: "কথোপকথন" } as LessonBlock;
    await render(<BlockView b={block} lessonId={5} />);
    expect(screen.queryByText("কথোপকথন")).toBeNull();
  });
});
