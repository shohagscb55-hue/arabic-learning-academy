# Admin and content management (CMS)

Two tools, one set of rules:

- **Content panel** on the website, `/cms` (menu item "কনটেন্ট প্যানেল", visible to teachers and content
  roles): dashboard, review queue, content by type and status, preview exactly as learners will see it,
  approve / reject with a note / publish / archive, review history.
- **Django admin**, `/admin/`: the full editor for every model (37 modules: courses, units, chapters,
  lessons with blocks and translations, vocabulary, Saudi phrases and dialogues, culture topics, books,
  editions, volumes and tables of contents, exercises, questions, exams, audio and the TTS queue, AI usage,
  users and roles, push devices, audit log, …).

## Roles

| | teacher | content manager | admin | super admin |
|---|---|---|---|---|
| write drafts, submit for review | ✓ | ✓ | ✓ | ✓ |
| approve / publish / reject / archive | | ✓ | ✓ | ✓ |
| edit or delete published content | | ✓ | ✓ | ✓ |
| users, roles, AI usage, push, audit log (read) | | | ✓ | ✓ |
| grant admin roles | | | | ✓ |

Students and premium students have no access. Learners' private data (their uploaded book pages, progress,
AI conversations) is visible to admins only. Django-admin permissions are derived from the roles
(`accounts/permissions_backend.py`), so there are no per-user permission rows to maintain; a staff account
created with `createsuperuser` counts as a content manager.

## Workflow

`draft → in_review → published → archived` (see `core/workflow.py`):

| action | from | to | who |
|---|---|---|---|
| submit | draft | in review | authors |
| approve | in review | published | publishers |
| publish | draft, in review | published | publishers |
| reject (note required) | in review | draft | publishers |
| archive | published | archived | publishers |
| reopen | archived, published | draft | publishers |

New content from teachers always starts as a draft. Every transition is written to the audit log with the
note; that log is the item's review history. Learners and the public website only ever see published
content; publishing refreshes the website's cached pages automatically.

API: `GET /api/v1/cms/dashboard/`, `GET /api/v1/cms/content/?type=&status=&q=`,
`POST /api/v1/cms/content/{type}/{id}/transition/` (`action`, `note`),
`GET …/{type}/{id}/preview/`, `GET …/{type}/{id}/history/`. Types: course, lesson, expression, dialogue,
culture.
