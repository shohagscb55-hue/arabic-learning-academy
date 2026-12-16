/**
 * Arabic typing practice: pure helpers (no React, no imports) so they can be tested with `node --test`.
 */

export type LetterKind = "letter" | "form" | "diacritic";

export interface TypingLetter {
  character: string;
  kind: LetterKind;
  letter_name_ar: string;
  bengali_pronunciation: string;
  sound_bn: string;
}

/** What the last edit of the text did. */
export type TypedEvent =
  | { type: "letter"; char: string }      // one letter / hamza form / lam-alif was added
  | { type: "diacritic"; char: string }   // a haraka was added (never spoken as a letter)
  | { type: "space" }                     // a word may be complete
  | { type: "paste"; text: string }       // several characters at once: shown, not spoken letter by letter
  | { type: "other"; text: string }       // Latin, Bengali, digits, punctuation …
  | { type: "delete" }
  | { type: "none" };

const DIACRITICS = /^[ً-ْٰ]$/;
const ARABIC_LETTER = /^[ء-غف-ي]$/;
const LAM_ALIF = /^ل[اأإآ]$/; // the lam-alif key types two characters

/** The part of `next` that is new compared with `prev` (works for typing, paste and edits in the middle). */
export function diffText(prev: string, next: string): { inserted: string; removed: number } {
  let start = 0;
  while (start < prev.length && start < next.length && prev[start] === next[start]) start++;
  let endPrev = prev.length;
  let endNext = next.length;
  while (endPrev > start && endNext > start && prev[endPrev - 1] === next[endNext - 1]) {
    endPrev--;
    endNext--;
  }
  return { inserted: next.slice(start, endNext), removed: endPrev - start };
}

export function classify(prev: string, next: string): TypedEvent {
  const { inserted, removed } = diffText(prev, next);
  if (!inserted) return removed ? { type: "delete" } : { type: "none" };
  if (LAM_ALIF.test(inserted)) return { type: "letter", char: "لا" };
  if (inserted.length > 1) return { type: "paste", text: inserted };
  if (/\s/.test(inserted)) return { type: "space" };
  if (DIACRITICS.test(inserted)) return { type: "diacritic", char: inserted };
  if (ARABIC_LETTER.test(inserted)) return { type: "letter", char: inserted };
  return { type: "other", text: inserted };
}

/** Whitespace-separated words that contain at least one Arabic letter. */
export function arabicWords(text: string): string[] {
  return text.split(/\s+/).filter((w) => /[ء-ي]/.test(w));
}

/** The word the cursor is in (or just after), and its start/end offsets. */
export function wordAt(text: string, cursor: number): { word: string; start: number; end: number } {
  let start = cursor;
  while (start > 0 && !/\s/.test(text[start - 1])) start--;
  let end = cursor;
  while (end < text.length && !/\s/.test(text[end])) end++;
  return { word: text.slice(start, end), start, end };
}

/** Letters only (harakat removed, hamza/alif forms kept) — for comparing a typed word with a dictionary entry. */
export function stripHarakat(text: string): string {
  return text.replace(/[ً-ٰٟـ]/g, "").trim();
}

export function countLetters(text: string): number {
  return Array.from(text).filter((c) => ARABIC_LETTER.test(c)).length;
}

// ------------------------------------------------------------------------------------------ keyboard
/** One key of the standard Windows "Arabic (101)" layout, by physical key code. */
export interface ArabicKey {
  code: string;
  latin: string;
  base: string;
  shift?: string;
}

export const KEY_ROWS: ArabicKey[][] = [
  [
    { code: "Backquote", latin: "`", base: "ذ", shift: "ّ" },
  ],
  [
    { code: "KeyQ", latin: "Q", base: "ض", shift: "َ" },
    { code: "KeyW", latin: "W", base: "ص", shift: "ً" },
    { code: "KeyE", latin: "E", base: "ث", shift: "ُ" },
    { code: "KeyR", latin: "R", base: "ق", shift: "ٌ" },
    { code: "KeyT", latin: "T", base: "ف", shift: "لإ" },
    { code: "KeyY", latin: "Y", base: "غ", shift: "إ" },
    { code: "KeyU", latin: "U", base: "ع" },
    { code: "KeyI", latin: "I", base: "ه" },
    { code: "KeyO", latin: "O", base: "خ" },
    { code: "KeyP", latin: "P", base: "ح", shift: "؛" },
    { code: "BracketLeft", latin: "[", base: "ج" },
    { code: "BracketRight", latin: "]", base: "د" },
  ],
  [
    { code: "KeyA", latin: "A", base: "ش", shift: "ِ" },
    { code: "KeyS", latin: "S", base: "س", shift: "ٍ" },
    { code: "KeyD", latin: "D", base: "ي" },
    { code: "KeyF", latin: "F", base: "ب" },
    { code: "KeyG", latin: "G", base: "ل", shift: "لأ" },
    { code: "KeyH", latin: "H", base: "ا", shift: "أ" },
    { code: "KeyJ", latin: "J", base: "ت" },
    { code: "KeyK", latin: "K", base: "ن", shift: "،" },
    { code: "KeyL", latin: "L", base: "م" },
    { code: "Semicolon", latin: ";", base: "ك" },
    { code: "Quote", latin: "'", base: "ط" },
  ],
  [
    { code: "KeyZ", latin: "Z", base: "ئ" },
    { code: "KeyX", latin: "X", base: "ء", shift: "ْ" },
    { code: "KeyC", latin: "C", base: "ؤ" },
    { code: "KeyV", latin: "V", base: "ر" },
    { code: "KeyB", latin: "B", base: "لا", shift: "لآ" },
    { code: "KeyN", latin: "N", base: "ى", shift: "آ" },
    { code: "KeyM", latin: "M", base: "ة" },
    { code: "Comma", latin: ",", base: "و" },
    { code: "Period", latin: ".", base: "ز" },
    { code: "Slash", latin: "/", base: "ظ", shift: "؟" },
  ],
];

const BY_CODE = new Map(KEY_ROWS.flat().map((k) => [k.code, k]));

/** What the Arabic layout would type for a physical key, or null (used when the computer has no Arabic keyboard). */
export function mapPhysicalKey(code: string, shift: boolean): string | null {
  const key = BY_CODE.get(code);
  if (!key) return null;
  return shift ? key.shift ?? null : key.base;
}

/** The physical key that types this character (for highlighting), or null. */
export function keyForChar(char: string): { code: string; shift: boolean } | null {
  for (const k of BY_CODE.values()) {
    if (k.base === char) return { code: k.code, shift: false };
    if (k.shift === char) return { code: k.code, shift: true };
  }
  return null;
}

/** True when a key press is a plain character key (not Backspace, Shift, Ctrl, arrows …). */
export function isCharacterKey(e: { key: string; ctrlKey: boolean; metaKey: boolean; altKey: boolean }): boolean {
  return e.key.length <= 2 && !e.ctrlKey && !e.metaKey && !e.altKey;
}

// ------------------------------------------------------------------------------------------ lessons
const HARAKA_OR_TATWEEL = /^[ً-ٰٟـ]$/;
const PUNCTUATION = /^[.،؟?,!؛;:«»"'()\-]$/;

/**
 * The characters the learner must type, one unit per character. Normal (loose) lessons drop harakat and
 * punctuation; strict lessons keep them. Runs of spaces count as one space; leading spaces are dropped and, for the
 * target (`keepEnd` false), trailing ones too.
 */
export function lessonUnits(text: string, strict: boolean, keepEnd = false): string {
  let units = "";
  for (const c of text) {
    if (c === "ـ" || (!strict && (HARAKA_OR_TATWEEL.test(c) || PUNCTUATION.test(c)))) continue;
    if (/\s/.test(c)) {
      if (units && !units.endsWith(" ")) units += " ";
      continue;
    }
    units += c;
  }
  return keepEnd ? units : units.trimEnd();
}

export type UnitState = "correct" | "wrong" | "pending";

/** Each target unit: typed right, typed wrong, or not typed yet. */
export function compareUnits(target: string, typed: string): UnitState[] {
  return Array.from(target, (c, i) => (i >= typed.length ? "pending" : typed[i] === c ? "correct" : "wrong"));
}

/** Mistakes made by one edit: only characters added at the end are judged (fixing earlier text is not a mistake). */
export function newMistakes(target: string, prev: string, next: string): number {
  if (next.length <= prev.length || !next.startsWith(prev)) return 0;
  let wrong = 0;
  for (let i = prev.length; i < next.length; i++) if (next[i] !== target[i]) wrong++;
  return wrong;
}

export type WordState = "correct" | "wrong" | "current" | "pending";

/**
 * The target's words as shown (with harakat), each with its state. Colouring whole words keeps the Arabic letters
 * joined, which colouring single letters would break.
 */
export function lessonWords(text: string, strict: boolean, typed: string): { text: string; state: WordState }[] {
  const target = lessonUnits(text, strict);
  const states = compareUnits(target, typed);
  let pos = 0;
  return text.split(/\s+/).filter(Boolean).map((word) => {
    const len = lessonUnits(word, strict).length;
    const start = pos;
    const end = start + len;
    if (len) pos = end + 1;
    const mine = states.slice(start, end);
    let state: WordState;
    if (mine.includes("wrong") || (typed.length > end && typed[end] !== " " && end < target.length)) state = "wrong";
    else if (len && mine.every((s) => s === "correct")) state = "correct";
    else if (typed.length >= start && typed.length <= end) state = "current";
    else state = "pending";
    return { text: word, state };
  });
}

// ------------------------------------------------------------------------------------------ timed test
/** Practice items for a timed test: single words from the word lessons, or whole phrases and sentences. */
export function testItems(lessons: { level: number; target_text: string }[], kind: "words" | "sentences"): string[] {
  const items = kind === "words"
    ? lessons.filter((l) => l.level >= 3 && l.level <= 5).flatMap((l) => l.target_text.split(/\s+/))
    : lessons.filter((l) => l.level >= 6 && l.level <= 7).map((l) => l.target_text.trim());
  return [...new Set(items.filter(Boolean))];
}

/**
 * A long shuffled text for a timed test: the items in random order, reshuffled and repeated until the text has at
 * least `minUnits` typeable characters, so nobody runs out of text before the time is up.
 */
export function buildTestText(items: string[], minUnits: number, random: () => number = Math.random): string {
  if (!items.length) return "";
  const out: string[] = [];
  let units = 0;
  while (units < minUnits) {
    const deck = [...items];
    for (let i = deck.length - 1; i > 0; i--) {
      const j = Math.floor(random() * (i + 1));
      [deck[i], deck[j]] = [deck[j], deck[i]];
    }
    if (out.length && deck[0] === out[out.length - 1] && deck.length > 1) deck.push(deck.shift()!); // no repeat
    for (const item of deck) {
      out.push(item);
      units += lessonUnits(item, false).length + 1;
    }
  }
  return out.join(" ");
}

/** Result of a test: correct characters in place, plus everything that was typed. */
export function testScore(target: string, typed: string): { correct: number; typed: number } {
  const states = compareUnits(target, typed.trimEnd());
  return { correct: states.filter((s) => s === "correct").length, typed: Math.min(typed.trimEnd().length, target.length) };
}

// ------------------------------------------------------------------------------------------ letter mistakes
export interface LetterTally {
  attempts: number;
  mistakes: number;
  typed_instead: Record<string, number>;
}

/**
 * Count which target letters were typed right or wrong by one edit. Only characters typed right after a correct
 * prefix are judged: once the text is off by one, the following letters would be "wrong" only because of the shift.
 * Spaces and harakat in the target are not letters and are not counted.
 */
export function tallyLetters(tally: Record<string, LetterTally>, target: string, prev: string, next: string): void {
  if (next.length <= prev.length || !next.startsWith(prev)) return;
  let i = 0;
  while (i < prev.length && prev[i] === target[i]) i++;
  if (i < prev.length) return; // an earlier mistake is still there
  for (; i < next.length && i < target.length; i++) {
    const expected = target[i];
    const typed = next[i];
    if (ARABIC_LETTER.test(expected)) {
      const t = (tally[expected] ??= { attempts: 0, mistakes: 0, typed_instead: {} });
      t.attempts++;
      if (typed !== expected) {
        t.mistakes++;
        const key = /\s/.test(typed) ? " " : typed;
        t.typed_instead[key] = (t.typed_instead[key] ?? 0) + 1;
      }
    }
    if (typed !== expected) break; // the rest of this edit follows a mistake
  }
}

/** "Shift + H"-style label of the key that types a character on the Arabic 101 keyboard, or null. */
export function keyLabel(char: string): string | null {
  const key = keyForChar(char);
  if (!key) return null;
  const latin = BY_CODE.get(key.code)?.latin ?? key.code;
  return key.shift ? `Shift + ${latin}` : latin;
}
