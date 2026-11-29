# Content: lessons, starter files, textbook tables of contents

## Lessons are made of blocks

A lesson has an optional introduction (`explanation_*`) and an ordered list of **blocks**:

| kind | holds |
|---|---|
| `text`, `grammar`, `tip` | Markdown in `body_bn` (+ `body_en`, other languages as translation rows) |
| `vocabulary` | selected words of the lesson |
| `expressions` | selected phrases |
| `dialogue` | one dialogue |
| `audio` | one recording (with an optional caption) |
| `exercise` | one exercise; the learner opens it from the block |
| `revision` | earlier lessons whose words are repeated (`review_lessons`) |

Editors compose blocks in the Django admin (lesson page → *Lesson blocks*) or through
`/api/v1/lesson-blocks/` (content roles only). Learners' own textbook-reference lessons have no blocks;
their introduction holds the learner's notes.

A lesson counts as available in a language only when **all** its text blocks (and the introduction, if any)
exist in that language (`available_languages`). The website then shows it as that language; otherwise it
says the text is only in Bengali and points search engines at the Bengali page.

## Starter content lives in data files

`backend/content/starter/` holds the original starter curriculum as JSON (`manifest.json` lists the files):
books, one file per course (units → chapters → lessons with words, phrases, dialogues, exercises with
answers, and blocks), culture topics and unattached phrases. There is no content in Python code.

```bash
python manage.py seed_content              # = import_content content/starter (idempotent)
python manage.py import_content <dir>      # any directory with a manifest.json
python manage.py export_content [<dir>]    # write the current shared content back to files
```

- Imports match rows by natural keys (course/unit/chapter/lesson slugs, a word's Arabic within its lesson,
  a phrase's situation + Arabic, dialogue slug, exercise/question order). Re-running updates in place, so
  learners' progress, saved words, answers and generated audio stay attached.
- Nothing is deleted. Only answer options, dialogue lines and a lesson's blocks are replaced when they differ.
- An import runs in one transaction: a bad reference (unknown phrase, word, lesson) aborts it with a message
  and changes nothing.
- Audio files are not part of the content files; run `generate_audio` after a fresh import (see
  `docs/DEPLOYMENT.md`). A recording attached to an `audio` block must be re-attached in the admin.
- The test suite imports the files into an empty database, exports again and requires identical files.

Typical workflow: edit in the admin → `export_content` → review the diff → commit.

## Textbook tables of contents (TOC)

Nothing about the Madinah or Bayna Yadayk books is filled in from memory. An admin types the TOC from the
printed edition:

```bash
python manage.py toc_template madinah-arabic-course -o madinah-toc.csv   # header + one hint row per volume
# fill in: volume, part, number, title_ar (as printed), title_bn, page_start, page_end
python manage.py import_toc madinah-arabic-course madinah-toc.csv --dry-run   # validate only
python manage.py import_toc madinah-arabic-course madinah-toc.csv             # import / update
```

Validation rejects unknown volumes, duplicate lesson numbers, missing Arabic titles and page ranges that
run backwards, and warns about gaps in the numbering or overlapping pages.

Then compare the imported entries with the book once more and mark the **edition** verified: Django admin
(*Book editions* → action "I checked the table of contents…") or
`POST /api/v1/books/editions/{id}/verify-toc/ {"verified": true}`. Verification is refused while a volume
of the edition has no entries, and **any later change to an entry withdraws it** until it is checked again.

Only verified entries are offered to learners (`GET /api/v1/books/toc/?verified=true`). When a learner adds
a lesson from their own book and picks an entry, its title, volume and reference ("Book 1, Lesson 3
(pp. 12–18)") are filled in automatically.

## Revision

Every graded answer (practice and exams) updates a per-learner schedule. A question answered wrong enters
box 1 and comes back the next day; answering it correctly when it is due moves it to the next box
(1, 2, 4, 8, 16 days); a correct answer in the last box marks it mastered. Answering early does not move it.
`GET /api/v1/revision/` returns today's questions (without answer keys), due saved words, counts and weak
topics; answers go through the normal `exercises/questions/{id}/check/` endpoint.

## Saudi dialect: situations, regions, dialogues

- **14 situations** (greetings … emergency). Every situation must keep at least 4 published main phrases
  (checked automatically).
- **Regions**: `general` (used across the Kingdom), `najdi`, `hijazi`, `eastern`, `southern`. A phrase
  that is typical of one region is linked to the general phrase with the same meaning (`variant_of`), e.g.
  Najdi وِشْ لَوْنَك؟ and Hijazi إِيش أَخْبَارَك؟ under كَيْفَك؟. Rules: same situation, a real region
  (not `general`), one variant per region, no chains. Learners see variants inside the main phrase and can
  filter the phrasebook by region.
- **Dialogues**: each situation has a short Saudi dialogue, built from the phrases of that lesson and shown
  as a dialogue block in the Saudi lesson.

### Review before publishing

Dialect content written for the app (the 14 dialogues and the regional forms added in milestone 7) is stored
with status **`in_review`**: learners and the public site do not see it. A native Saudi speaker should read
it, fix anything unnatural, and publish it in the Django admin (*Dialogues* / *Arabic expressions* → select →
"Publish selected"). Then run `export_content` so the starter files record the published status.
The automatic checks below cannot judge whether a dialect form sounds natural.

## Automatic content checks

```bash
python manage.py validate_content            # errors fail (exit code 1); --strict also fails on warnings
```

Checks: Arabic fields contain Arabic and no Latin letters; Bengali fields (pronunciation, meanings, notes)
are in Bengali script; English meanings contain no Bengali/Arabic; a `saudi`/`both` phrase has its Saudi
form and a `fusha`/`both` phrase its Fusha form; examples have pronunciation and translation; regional
variant rules; dialogues have at least two lines and two speakers, and every line has Arabic, pronunciation
and meaning; legal culture topics cite an official `https` source on `gov.sa` / `absher.sa` and name it;
topics in the *laws* category are legal topics; every situation has enough phrases. The test suite runs the
same checks on the starter files.

## Culture: legal review dates

Legal topics must be re-checked against their official source every `review_interval_days` (default 180).

| status | meaning | shown to learners |
|---|---|---|
| `unverified` | the source was never checked | "not yet checked" warning |
| `verified` | checked within the interval | check date and next check date |
| `review_due` | the interval has passed | "re-check overdue — the rules may have changed" |

Record a check in the admin (*Cultural topics* → "I checked the official source today") or with
`POST /api/v1/culture/topics/{slug}/mark-checked/` (content roles; optional `checked_on`, `source_url`,
`source_name`; future dates and non-https URLs are refused; every check is written to the audit log).
`manage.py culture_review_due` lists unverified, overdue and soon-due topics; with `--fail` it exits with an
error, for a daily cron job that alerts the team. Checking a source means reading the official page:
nothing in the app marks a topic verified on its own.

