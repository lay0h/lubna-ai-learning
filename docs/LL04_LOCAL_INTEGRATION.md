# LL-04 local integration

Open [http://127.0.0.1:8775/](http://127.0.0.1:8775/) and sign in with the synthetic student whose LL-03 station is complete. In **عالم سر الكلام**, open **كيف أرد عليك؟**. LL-05 stays unavailable. This is the unified Flutter student app with the React activity embedded in its existing hybrid route.

The station keeps the canonical `prediction` lesson ID and T10 owner. Its local overlay is `1.1.0-draft.ll04.reply.1` and has four steps: three ungraded continuation rounds, corpus-backed continuation bars with a choice between the sports and space books, a deterministic reply illustration from the ocean book, and a three-item independent challenge. Percentages and raw counts are not shown. The reply illustration is not a live answer: it starts from the authored fragment, uses only the last two words in one sentence at a time, selects the most observed next word with a stable lexical tie-break, and explicitly stops at sentence end, no match, or the authored limit. It does not back off to a different calculation.

Next-word counts and source sentence identifiers use the original LL-02 ten-book corpus. The corpus file is byte-identical to LL-02 and is checked against the pinned `ar-nextword-v1` SHA-256 before the route serves the activity. No new corpus or migration is needed.

The authenticated `POST /v1/schools/{school_slug}/learning/language/v1/prediction` route uses the shared classroom-scoped `LessonProgress` and append-only `ActivityAttempt` tables. The adapter reuses the existing student session, revisions, idempotency, membership authorization, RLS, and prerequisite check. Saved state contains the active step, selected book, exact counts and probabilities, selected continuations, source IDs, and explicit stop reason. The browser receives only choice labels, relative bar lengths, and one opaque assessment question at a time.

The assessment draws one unseen question from each of the three allowlisted strands in `server-review/simple_overlay.protected.json`. The original 32-item bank, answer keys, corpus, draft RAG entries, and misconception records were retained without edits. Question IDs, option IDs, keys, correctness, and feedback are not returned to the student. Independent results are stored as attempt evidence, but this draft does not grant mastery, a skill, or LL-05 access. The knowledge drafts remain review material; they are not added to live RAG. Any durable mastery and later progression still need the relevant educator, T15, and T16 approval.

Existing `prediction` progress on a different content release stays pinned to the standard T03 route. The new overlay is used for new LL-04 progress and resumes only its own version. LL-01, LL-02, and LL-03 routes and evidence remain in place.

## Local verification

From the repository root, validate the supplied pack:

```powershell
backend/.venv/runtime/Scripts/python.exe curriculum/drafts/ll-04/LABNA_LL04_Simple_Reply_Pack/validate.py
```

Run backend tests against disposable local PostgreSQL from `backend/`:

```powershell
$env:PYTHONPATH = (Resolve-Path .venv/ll01-tokenizer).Path
$env:LUBNA_TEST_DATABASE_URL = 'postgresql+psycopg://postgres@127.0.0.1:55471/lubna_test_ll01_review'
.venv/runtime/Scripts/python.exe -m pytest -q --tb=short -k 'not ll01_student_journey' tests/test_language_prediction.py tests/test_language_context.py tests/test_language_library.py tests/test_language_lab.py
```

For the signed-in browser replay from `apps/student/hybrid/`, point the test at an ignored synthetic student fixture with LL-03 complete:

```powershell
$env:LABNA_LANGUAGE_FIXTURE = '..\..\..\backend\.venv\explorer-fixture.json'
$env:LABNA_REPLY_TEST_ORIGIN = 'http://127.0.0.1:8775'
node reply-student-test.mjs
```

The synthetic review student has already used the three fresh independent assessment items during the first full browser run. Later replays correctly show the protected “no new questions” state rather than recycling those items; backend tests cover fresh assessment assignment, submissions, and persistence.

`npm.cmd run build` in `apps/student/hybrid/` stages the React overlay into Flutter assets. Build the local web app from `apps/student/` with the existing development defines used by the LL-03 preview. No database migration or shared Supabase operation is part of this integration.

The package validator, LL-04 backend flow, LL-02/LL-03 regression tests, hybrid build, and signed-in browser test are the local acceptance checks. The LL-01 journey test is deselected in this sandbox because its isolated SentencePiece runtime files are inaccessible here; the test reaches the LL-01 tokenizer and errors before completing that route. Physical iPad/iPhone and screen-reader testing remains a team review step.
