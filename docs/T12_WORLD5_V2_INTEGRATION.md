# T12 V2 — World 5 local integration

## Scope and source

The five-station experience is connected to the existing student world map through the current Flutter-hosted React hybrid screen. Its source is the extracted `curriculum/drafts/t12-world5/LABNA_T12_World5_Codex_Pack/` package. The authored Arabic copy, item IDs, response examples, answer material, objectives, and draft knowledge are versioned as `t12-v2-proposal.1`; the pack and all derived curriculum exports remain educator-review drafts.

The implementation reuses the teammate-owned T12 V1 pure input-safety helper from `origin/feature/t12-prompt-lab` snapshot `eae5d13af2efe3e0a8fc39d70a3ef252cc4f3fed`. Only `checkSafety` is called in the browser. The V1 grading and simulation helpers are not used. The teammate branch and its UI were not modified.

| Station | Stable lesson ID | Stable activity ID | Items |
| --- | --- | --- | ---: |
| اكتشف الفرق | `different-prompts` | `prompt-lab.different-prompts` | 3 |
| وش ناقص طلبي؟ | `add-context` | `prompt-lab.add-context` | 4 |
| ركّب طلبك | `create-prompt` | `prompt-lab.create-prompt` | 3 |
| الحين دورك! | `prompt-coach` | `prompt-lab.prompt-coach` | 3 |
| المهمة الخارقة | `refine-compare` | `prompt-lab.refine-compare` | 1 |

Pack item IDs `PL01-*` through `PL05-*` are used as authored. No historical curriculum release was edited. The existing `LessonProgress`, `ActivityAttempt`, and `ActivityHint` tables are reused; no migration is required.

## Hybrid and API contract

The Flutter host accepts only the versioned `prompt-lab-v2` bridge action, five known station IDs, enumerated commands, bounded IDs, fragment selections, or justification IDs. There is no text field in the bridge schema. The React component receives the signed-in learner’s existing avatar HTML/config and uses the shared `CompanionMessage` component. It does not import the protected answer-key JSON or RAG files.

The student-only routes are behind `LUBNA_PROMPT_LAB_V2_STUDENT_FLOW=true` and reject startup unless the configured runtime database is loopback:

- `POST /v1/schools/{school_slug}/learning/prompt-lab/v2/stations/{stage}` with `start`, `resume`, `reveal`, `answer`, `resend`, `send`, `next`, `hint`, `practice-step`, `lock-independent`, `justification`, or `complete`.
- `GET /v1/schools/{school_slug}/learning/prompt-lab/v2/stations/{stage}/result` returns append-only event metadata, correctness where server-scored, timestamps, completion, and `mastery: null`.
- Existing `GET /v1/schools/{school_slug}/learning/worlds` replaces the five World 5 roadmap nodes only when the local feature flag is enabled.

All mutations use the T03 authenticated principal, active school/classroom/membership scope, revision checks, and event UUID idempotency. The route relies on the current RLS/table policies and creates no alternate identity or progress system. Student selection and authored fragment IDs are recorded; the backend calculates correctness and resolves all 48 prompt-fragment combinations. It returns only the active item and selected authored response, never grading keys, correct fragment sets, or scoring rationale. Retry feedback does not disclose the correct option.

## Child-text privacy and evidence boundary

There is no approved policy in this repository allowing transient server processing of children’s free text. Therefore:

- Stations 4–5 keep drafts in browser memory only. The safety helper runs locally. Text is not sent to Flutter, FastAPI, analytics, logs, RAG, or session replay.
- Station 4 can record local-practice completion and hint indices without text; those events have `correct: null` and `rawTextPersisted: false`. The draft is lost on reload, and the learner resumes at the item checkpoint.
- Station 5 locks the first draft in browser memory, then records only the item ID and the learner’s chosen justification IDs. It displays a clearly labeled authored comparison example after locking. No prompt suitability or justification grade is calculated. Its record is `correct: null`, and its completion is not mastery.
- The client rejects an unexpected bridge field, and the FastAPI request schema forbids extra fields. Raw input cannot accidentally be included in a T03 request.

The first three choice-based stations have server-authoritative correctness. All five stations have server-pinned draft release and resumable item state, but only safe IDs and non-text metadata are persisted. No mastery threshold, skill award, or teacher authorization is inferred.

## Knowledge and curriculum review exports

Run:

```powershell
python curriculum/drafts/t12-world5/LABNA_T12_World5_Codex_Pack/validate.py
python curriculum/drafts/t12-world5/prepare_review.py
```

The generated `curriculum/drafts/t12-world5/rag-review/` exports contain 20 knowledge chunks, 14 misconception hypotheses, 7 proposed objectives, 14 scenario mappings, and a T03 ID crosswalk. They are marked `draft_pending_educator_review`, `runtimeAllowed: false`, and `student_index: false`. General knowledge chunks remain world-scoped. No scenario mapping, protected answer, key, rationale, rubric, or assessment bank is emitted to the RAG corpus. No vector index is built or queried.

The configurable objective links to upstream `PL-01` and `PL-02` remain proposals. The source package’s `PL-V2-VERIFY` and `PL-V2-AGENCY` objectives are preserved, but are not asserted from one response.

## Remaining integration decisions

- **T16:** teacher-controlled release/approval for major progression is not present in this branch. V2 remains loopback-only and all five local roadmap entries are for development review; do not deploy or use for real classes until T16’s authorization contract is connected.
- **T15:** approve an independent text-processing policy and assessment rubric before server grading of stations 4–5. Until then, final free-text assessment evidence is explicitly ungraded.
- **T04:** any tutor explanations, RAG indexing, or dynamic dialogue require approved knowledge content and a scoped tutor interface. No external model, RAG runtime, or free chat was added.
- **T13:** no adaptive recommendation, misconception diagnosis, or mastery decision is implemented.
- **Content review:** the package labels its copy, objectives, knowledge, response pools, and mappings as drafts. Structural validation does not replace educator review of language, semantic equivalence, scoring rules, science explanations, or safe examples.
- **Local database:** API integration tests and the authenticated preview require a disposable loopback PostgreSQL database. Supabase is deliberately not used.

## Checks run in this worktree

- T12 pack validator: 5 stations, 14 items, 20 knowledge chunks, 14 misconceptions, 7 objectives, 14 mappings, and 48 fragment combinations structurally checked.
- Derived draft exports: IDs, scopes, reference integrity, and draft/runtime flags validated.
- Upstream T12 V1 helper tests: run from the read-only branch snapshot in an ignored temporary folder.
- T12 backend pure tests: manifest, all 48 deterministic reply combinations, and raw-text rejection schema. Database integration test requires a disposable loopback PostgreSQL URL and is skipped when absent.
- React/TypeScript build: passed (`npm run build`). The existing Playwright responsive smoke passed at 320×640, 390×844, 820×1180, 1180×820, and 1440×900; it exercises the shared hybrid shell and Discovery World fixture, not the authenticated T12 journey.
- Flutter analysis: passed with no issues. Flutter widget suite: 16 passed; two live integration tests were skipped because `LUBNA_E2E_FIXTURE` and `LUBNA_T03_E2E_FIXTURE` were not configured (`live_t01_test.dart` and `live_learning_test.dart`).
- Backend suite: 28 passed, 19 skipped. The focused T12 suite was 4 passed, 1 skipped; its authenticated persistence/isolation test and other live database tests were skipped because `LUBNA_TEST_DATABASE_URL` did not point to a disposable loopback PostgreSQL database.
- No PostgreSQL service or integrated preview service is running in this worktree, so a full authenticated T12 browser journey and working preview URL could not be verified. The shared Supabase project was not contacted. Start a disposable loopback PostgreSQL instance, configure the synthetic fixture variables, and rerun the skipped integration tests before local end-to-end review.
