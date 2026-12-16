// Run with `npm test` (Node 24 strips the TypeScript types itself).
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  arabicWords, classify, countLetters, diffText, isCharacterKey, keyForChar, mapPhysicalKey, stripHarakat, wordAt,
} from "../src/lib/typing.ts";

const ALPHABET = "ابتثجحخدذرزسشصضطظعغفقكلمنهوي";

test("every one of the 28 letters is a letter event", () => {
  for (const c of ALPHABET) assert.deepEqual(classify("", c), { type: "letter", char: c }, c);
});

test("hamza forms, ta marbuta and alif maqsura are letters", () => {
  for (const c of "ءأإآؤئةى") assert.equal(classify("كت", "كت" + c).type, "letter", c);
});

test("diacritics are never letters", () => {
  for (const c of "ًٌٍَُِّْٰ") {
    assert.deepEqual(classify("ب", "ب" + c), { type: "diacritic", char: c });
  }
});

test("lam-alif key (two characters) is one letter", () => {
  assert.deepEqual(classify("", "لا"), { type: "letter", char: "لا" });
  assert.deepEqual(classify("ب", "بلأ"), { type: "letter", char: "لا" });
});

test("space, delete, paste, other scripts", () => {
  assert.equal(classify("كتاب", "كتاب ").type, "space");
  assert.equal(classify("كتاب", "كتا").type, "delete");
  assert.deepEqual(classify("", "مدرسة جميلة"), { type: "paste", text: "مدرسة جميلة" });
  assert.equal(classify("", "ক").type, "other");
  assert.equal(classify("", "a").type, "other");
  assert.equal(classify("x", "x").type, "none");
});

test("insert in the middle of the text", () => {
  assert.deepEqual(diffText("كاب", "كتاب"), { inserted: "ت", removed: 0 });
  assert.deepEqual(classify("كاب", "كتاب"), { type: "letter", char: "ت" });
  assert.deepEqual(diffText("كتاب", "كاب"), { inserted: "", removed: 1 });
});

test("words, current word, letters", () => {
  assert.deepEqual(arabicWords("مَدْرَسَة  جميلة school ১২"), ["مَدْرَسَة", "جميلة"]);
  assert.deepEqual(wordAt("هذا كتاب جميل", 6), { word: "كتاب", start: 4, end: 8 });
  assert.equal(stripHarakat("مَدْرَسَةٌ"), "مدرسة");
  assert.equal(countLetters("مَدْرَسَة!"), 5);
});

test("Arabic 101 key mapping", () => {
  assert.equal(mapPhysicalKey("KeyQ", false), "ض");
  assert.equal(mapPhysicalKey("KeyL", false), "م");
  assert.equal(mapPhysicalKey("KeyB", false), "لا");
  assert.equal(mapPhysicalKey("KeyQ", true), "َ");
  assert.equal(mapPhysicalKey("KeyH", true), "أ");
  assert.equal(mapPhysicalKey("Digit1", false), null);
  assert.equal(mapPhysicalKey("KeyU", true), null);
  for (const c of ALPHABET) assert.ok(keyForChar(c), `no key for ${c}`);
  assert.deepEqual(keyForChar("ّ"), { code: "Backquote", shift: true });
});

test("control keys are not character keys", () => {
  for (const key of ["Backspace", "Shift", "Control", "Alt", "Enter", "ArrowLeft", "Tab"]) {
    assert.equal(isCharacterKey({ key, ctrlKey: false, metaKey: false, altKey: false }), false, key);
  }
  assert.equal(isCharacterKey({ key: "م", ctrlKey: false, metaKey: false, altKey: false }), true);
  assert.equal(isCharacterKey({ key: "v", ctrlKey: true, metaKey: false, altKey: false }), false);
});

test("loose lessons ignore harakat and punctuation, strict ones keep harakat", async () => {
  const { lessonUnits } = await import("../src/lib/typing.ts");
  assert.equal(lessonUnits("أَنَا بِخَيْرٍ، وَالْحَمْدُ لِلَّهِ", false), "أنا بخير والحمد لله");
  assert.equal(lessonUnits("هَذَا كِتَابٌ.", false), "هذا كتاب");
  assert.equal(lessonUnits("كَيْفَ حَالُكَ؟", false), "كيف حالك");
  assert.equal(lessonUnits("بَ بِ", true), "بَ بِ");
  assert.equal(lessonUnits("  ب  ت ", false, true), "ب ت ");
});

test("typed text is compared unit by unit, and only new characters can be mistakes", async () => {
  const { compareUnits, newMistakes } = await import("../src/lib/typing.ts");
  assert.deepEqual(compareUnits("باب", "بب"), ["correct", "wrong", "pending"]);
  assert.equal(newMistakes("باب", "ب", "با"), 0);
  assert.equal(newMistakes("باب", "ب", "بب"), 1);
  assert.equal(newMistakes("باب", "بب", "ب"), 0); // backspace
  assert.equal(newMistakes("لا", "", "لا"), 0); // the lam-alif key types two right characters
});

test("lesson words are coloured as whole words", async () => {
  const { lessonWords } = await import("../src/lib/typing.ts");
  const text = "مِنْ فِي لَا";
  assert.deepEqual(lessonWords(text, false, "").map((w) => w.state), ["current", "pending", "pending"]);
  assert.deepEqual(lessonWords(text, false, "من ف").map((w) => w.state), ["correct", "current", "pending"]);
  assert.deepEqual(lessonWords(text, false, "من فب").map((w) => w.state), ["correct", "wrong", "pending"]);
  assert.deepEqual(lessonWords(text, false, "من في لا").map((w) => w.state), ["correct", "correct", "correct"]);
  assert.equal(lessonWords("هَذَا كِتَابٌ.", false, "")[1].text, "كِتَابٌ.");
});

test("timed-test text is long enough, shuffled from the lesson items", async () => {
  const { buildTestText, lessonUnits, testItems, testScore } = await import("../src/lib/typing.ts");
  const lessons = [
    { level: 3, target_text: "مِنْ فِي لَا" }, { level: 4, target_text: "بَاب بَيْت" },
    { level: 6, target_text: "شُكْرًا" }, { level: 7, target_text: "هَذَا كِتَابٌ." }, { level: 1, target_text: "ا ب" },
  ];
  assert.deepEqual(testItems(lessons, "words"), ["مِنْ", "فِي", "لَا", "بَاب", "بَيْت"]);
  assert.deepEqual(testItems(lessons, "sentences"), ["شُكْرًا", "هَذَا كِتَابٌ."]);
  let seed = 1;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const text = buildTestText(testItems(lessons, "words"), 200, rnd);
  assert.ok(lessonUnits(text, false).length >= 199);
  assert.equal(buildTestText([], 100), "");
  assert.deepEqual(testScore("باب بيت", "باب بت"), { correct: 5, typed: 6 });
});

test("letter mistakes are counted per expected letter, only after a correct prefix", async () => {
  const { tallyLetters, keyLabel } = await import("../src/lib/typing.ts");
  const t = {};
  tallyLetters(t, "قلم", "", "ق");
  tallyLetters(t, "قلم", "ق", "قك"); // ل typed as ك
  tallyLetters(t, "قلم", "قك", "قكم"); // after the mistake: not judged
  tallyLetters(t, "قلم", "قكم", "ق"); // backspace
  tallyLetters(t, "قلم", "ق", "قلم"); // two right letters at once
  assert.deepEqual(t["ق"], { attempts: 1, mistakes: 0, typed_instead: {} });
  assert.deepEqual(t["ل"], { attempts: 2, mistakes: 1, typed_instead: { "ك": 1 } });
  assert.deepEqual(t["م"], { attempts: 1, mistakes: 0, typed_instead: {} });
  const s = {};
  tallyLetters(s, "ب ت", "ب", "بت"); // a letter where a space was expected: spaces are not letters
  assert.deepEqual(s, {});
  assert.equal(keyLabel("ق"), "R");
  assert.equal(keyLabel("أ"), "Shift + H");
});
