# Arabic typing practice

Website pages: `/typing` (free typing), `/typing/lessons` (8-level course), `/typing/lessons/{id}`, `/typing/test`
(timed test). Typing progress also shows on `/dashboard` and `/progress`.

Android app: More → "আরবি টাইপিং" (`apps/mobile/src/app/typing/`: home with progress and lessons, lesson, test,
free typing). Phones without an Arabic keyboard can switch on the app's own on-screen Arabic keyboard. The app's
`src/lib/typing.ts` is a copy of the website's; a test fails if the two differ. Backend app: `backend/typing_practice`
(named so because `typing` would shadow Python's standard library).

## What happens when a key is pressed

- Every letter sound is downloaded and decoded **once** when the page opens (`apps/web/src/lib/letter-audio.ts`,
  Web Audio API), so a key press plays from memory without a network request. If audio fails, typing still works.
- Letters and hamza forms play their **name** (Mode A). "Real sound" (Mode B) plays the letter with fatha, kasra,
  damma (بَ بِ بُ), because a consonant cannot be pronounced alone; the page says so.
- Diacritics (harakat) are shown but never spoken. Shift, Backspace, Enter, arrows: no sound.
- A whole word is pronounced only after it is finished (space or Enter), after a short delay, never per key:
  1. the academy's stored recording, if the word is in Vocabulary or the Saudi expressions;
  2. otherwise the free server voice (MSA only);
  3. for Saudi words, the device's own Arabic voice. Saudi text is never read as MSA.

## Voices

There is one free server voice: Tiny-Voca `a000`, male, Modern Standard Arabic (see [TTS.md](TTS.md)). No
female voice and no Saudi server voice exist, so the pages offer no such choice.

## Lessons

38 original lessons in 8 levels, seeded by migration `0004_seed_lessons` (editable in Django admin → Typing
lessons): alphabet, keyboard rows and harakat, 2- and 3-letter words, common words, daily phrases, sentences, and
free typing. Bengali pronunciations and meanings should be reviewed by an Arabic teacher.

- Normal lessons ignore harakat and punctuation; lessons marked `strict` require harakat.
- A lesson counts as completed when it is finished with at least 90 % accuracy.
- Text is compared per character (`lessonUnits`, `compareUnits` in `apps/web/src/lib/typing.ts`); whole words are
  coloured, because colouring single Arabic letters breaks their joining.

## Speed and accuracy

Computed on the server from the numbers the page sends; numbers the client sends for speed are ignored.

- WPM = (correct characters ÷ 5) per minute. The pages say "৫টি অক্ষর = ১ শব্দ".
- CPM = correct characters per minute.
- Accuracy = correct ÷ (correct + wrong key presses) × 100. Fixing a mistake with Backspace does not undo it.
- Rejected: more correct than total, faster than 900 characters per minute, sessions longer than 3 hours, and tests
  longer than their length.

## Daily goal and letter mistakes

- Every saved session adds its minutes to today's goal under **writing** ("লেখা (টাইপিং)", target 5 minutes;
  the default daily plan is 50 minutes). It also keeps the learning streak.
- Lessons and tests send, per expected letter, how often it was typed and how often wrongly, and what was typed
  instead (`letters` in `POST typing/sessions/`). A letter is judged only when everything before it is right,
  so a missed letter does not make the following letters count as mistakes. Totals are kept in
  `TypingLetterStat`; `typing/stats/` lists the 5 letters with the highest error rate (at least 5 attempts and
  2 mistakes).

## API (`/api/v1/`)

| | |
|---|---|
| `GET typing/letters/` | letters, hamza forms, diacritics with audio links (public) |
| `GET typing/words/lookup/?q=` | meaning and Bengali pronunciation of a typed word |
| `GET typing/lessons/`, `typing/lessons/{id}/` | the course, with the learner's progress (public, progress when signed in) |
| `GET/POST typing/sessions/` | the learner's sessions; POST saves a finished lesson, test or free typing |
| `GET typing/progress/` | best result per lesson |
| `GET typing/stats/` | best/recent test results, practice time, last 14 days, completion per level, hardest letters |

## Audio files

`manage.py typing_generate_audio [--force] [--speed 0.9]` makes the letter names, syllables, examples and the
lesson audio (levels 3–7) with the free voice, using the text's own tashkeel. Files go to
`media/audio/letters/` and `media/audio/typing/`. Existing files are kept unless `--force`. When a lesson's
text is changed in the admin, its old audio is deleted automatically, so the next run makes the new one. On the server, run it
with resource limits (see [RUNBOOK.md](RUNBOOK.md)), e.g.
`systemd-run --wait --pipe --uid=<site user> -p MemoryMax=800M -p CPUQuota=100% -p Nice=10 ...`.

Measured on the live server (2026-12-16): the typing API answers in 3–10 ms; letter names are ~47 KB each (≈1.7 MB
for all, cached by the browser for 7 days); lesson audio 2.8 MB in total.

## Known limitations

- No leaderboard.
- In the app, a finished word is spoken by the stored recording or the phone's own voice (the website also uses
  the free server voice).
- The pronunciation of the generated audio comes from a small model; teachers should listen and report mistakes.
