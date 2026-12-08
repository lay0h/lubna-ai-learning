# LL-05 local integration handoff

LL-05 is the final station in the Language Lab student journey. The approved challenge pack is integrated as version `1.0.0-draft.ll05.final.1`, with stable lesson ID `ll-transfer` and activity ID `ll05-final-challenge`.

## Student journey

| Station | Stable ID | Student title | Runtime |
| --- | --- | --- | --- |
| LL-01 | `ll-01` | كيف أقرأ كلامك؟ | Original LL-01 implementation |
| LL-02 | `patterns` | كيف تعلمت الكلام؟ | Existing interactive library |
| LL-03 | `context` | كيف أعرف وش تقصد؟ | Existing deterministic context activity |
| LL-04 | `prediction` | كيف أرد عليك؟ | Preserved simplified response experience |
| LL-05 | `ll-transfer` | الحين عرفت سري! | Four-strand final challenge |

The map order remains teacher/progression-authoritative. LL-05 requires completed LL-04. Completing LL-05 records lesson completion but leaves mastery unset. Its final button navigates to the AI Detective map; it does not unlock any Detective station or change teacher approval.

At Language Lab entry, students can select one of six curated opening questions. Only its stable ID and source version are recorded; free text is not collected. LL-05 returns to the same question and reveals its authored answer only after all four challenges are submitted. A student with legacy LL-01 completion and no recorded opening question selects one in LL-05; copy explicitly avoids implying they chose it earlier.

## Assessment and persistence

The authenticated FastAPI routes are:

- `POST /v1/schools/{school_slug}/learning/language/v1/journey` with `resume` or `select-starter`.
- `POST /v1/schools/{school_slug}/learning/language/v1/ll-transfer` with `start`, `resume`, `next`, `answer`, or `restart`.

Progress uses the existing classroom-scoped `LessonProgress` and append-only `ActivityAttempt` models; there is no migration. Each challenge run assigns one unseen, randomized item per pack strand, with randomized option order and opaque submission tokens. Answer keys remain server-side. An answer response never includes correctness, the key, or instructional feedback. The completion response includes the curated opening answer. Attempt rows record version, curriculum/world/lesson/activity/item/objective/subskill IDs, selected option, server-scored correctness, run/attempt number, activity type, assistance/hints, duration, and server timestamp. Duplicate event IDs are idempotent, stale revisions are rejected, and all reads/writes are scoped to the authenticated membership's school, classroom, and student.

The package bank and answer key remain draft educational material. Exhausted fresh-item inventory returns a review-needed state rather than repeating a protected question. LL-05 is a completion celebration, not a mastery award. The supplied four-strand structure and policy remain provisional pending educational approval.

## Assets and source

The integration reuses the existing LL-02 `libraryCover` assets for image items and the existing `CompanionMessage`/student avatar bridge. The source content, six curated conversation starters, 16 draft assessment items, and protected key are in `curriculum/drafts/ll-05/LABNA_LL05_Final_Challenge_Pack/`. Protected assessment content is loaded only by the backend route and is not included in the React application bundle.

## Local review

Run the unified app from the repository root with the local synthetic development database configured in the shell. Set `LUBNA_DATABASE_URL` to the existing loopback-only development database and generate a local `LUBNA_T01_SECRET_KEY` in the process environment; do not copy the Supabase `.env` connection into this preview.

```powershell
cd apps/student/hybrid
npm.cmd run build
cd ..
flutter build web --no-pub --no-web-resources-cdn --no-wasm-dry-run --dart-define=T03_HYBRID=true --dart-define=T01_SCHOOL_SLUG=synthetic --dart-define=LABNA_DISCOVERY_PREVIEW=true
cd ../../backend
.\.venv\runtime\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8775
```

Open **http://127.0.0.1:8775/**. Use a synthetic student who has completed LL-04. For the development fixture used during this verification, the username is `explorer-review`; its password is held in the ignored local fixture file and is not copied into this guide.

## Verification and limitations

`apps/student/hybrid/language-final-student-test.mjs` exercises sign-in, map navigation, curated-question selection, four independent answers, reload/resume, authored answer reveal, companion presence, responsive widths, and the non-unlocking Detective transition. It is intentionally a one-run test against a synthetic local account because assessment attempts are durable evidence.

Verification for this local integration: hybrid TypeScript build passed; Flutter web build passed; the LL-05 pack validator passed; focused backend tests reported `4 passed, 2 skipped, 1 deselected`; and the signed-in browser flow passed through all four challenges and the Detective map transition. The two skipped backend cases require `LUBNA_TEST_DATABASE_URL` pointing to a disposable loopback PostgreSQL database, and were not pointed at the persistent development database. The LL-01 tokenizer journey was deselected because the bundled local SentencePiece runtime reports no `__version__`; LL-01 code and content were not changed.

The pack's own validator is `backend/.venv/runtime/Scripts/python.exe curriculum/drafts/ll-05/LABNA_LL05_Final_Challenge_Pack/validate.py`. The backend route uses existing T03 authorization and database models; no shared-database migration is required. Deployment still requires curriculum review/approval, a reviewed immutable curriculum release and stable content version, an approved assessment policy, and team coordination before any shared database or deployment change. No real child data, shared Supabase, external AI, or T04 service is used here.
