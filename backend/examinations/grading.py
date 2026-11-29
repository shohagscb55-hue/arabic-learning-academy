"""Server-side grading. An answer is only correct on an exact normalised match.

Normalisation forgives harakat, hamza seats, ta marbuta / ha, alef maqsura / ya, punctuation,
case and extra spaces — never the words themselves. Near misses get a hint but stay incorrect.
"""
from dataclasses import dataclass, field

from core.arabic import contains_arabic, normalize_any, similarity

from .models import Answer, Question


@dataclass
class GradeResult:
    is_correct: bool
    feedback_bn: str
    explanation_bn: str
    correct_answers: list[str] = field(default_factory=list)
    selected_answer: Answer | None = None
    near_miss: bool = False

    def as_dict(self):
        return {
            "is_correct": self.is_correct,
            "feedback_bn": self.feedback_bn,
            "explanation_bn": self.explanation_bn,
            "correct_answers": self.correct_answers,
            "near_miss": self.near_miss,
        }


CORRECT_BN = "সঠিক উত্তর! খুব ভালো। ✅"
WRONG_BN = "উত্তরটি সঠিক হয়নি। ❌"
EMPTY_BN = "কোনো উত্তর দেওয়া হয়নি।"
NEAR_MISS_BN = "প্রায় হয়ে গেছে! বানান বা শব্দের ক্রম আরেকবার দেখুন — তবে উত্তরটি এখনো সঠিক নয়।"


def grade(question: Question, *, response_text: str = "", answer_id: int | None = None) -> GradeResult:
    answers = list(question.answers.all())
    correct = [a for a in answers if a.is_correct]
    correct_texts = [a.text for a in correct]

    if question.is_choice:
        selected = next((a for a in answers if a.id == answer_id), None) if answer_id else None
        if selected is None:
            return GradeResult(False, EMPTY_BN, question.explanation_bn, correct_texts)
        if selected.is_correct:
            return GradeResult(True, selected.feedback_bn or CORRECT_BN, question.explanation_bn, correct_texts, selected)
        msg = WRONG_BN + (f" {selected.feedback_bn}" if selected.feedback_bn else "")
        return GradeResult(False, msg, question.explanation_bn, correct_texts, selected)

    text = (response_text or "").strip()
    if not text:
        return GradeResult(False, EMPTY_BN, question.explanation_bn, correct_texts)

    normalised = normalize_any(text)
    if any(normalised == normalize_any(c) for c in correct_texts):
        return GradeResult(True, CORRECT_BN, question.explanation_bn, correct_texts)

    near = contains_arabic(text) and any(similarity(text, c) >= 0.8 for c in correct_texts if contains_arabic(c))
    return GradeResult(False, NEAR_MISS_BN if near else WRONG_BN, question.explanation_bn, correct_texts, near_miss=near)
