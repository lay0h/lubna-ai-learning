# T11 V2 — AI Detective integration

World 4 now has a local, authenticated V2 route in the unified Flutter + React student journey. The supplied HTML and JavaScript are used as behavior references; the app renders React components inside the existing hybrid lesson frame and uses the signed-in student's saved LABNA avatar.

## Student journey

| Order | Stable lesson ID | Station | Version | Progress rule |
| --- | --- | --- | --- | --- |
| 1 | `t11v2-science` | مختبر الحقائق | `t11-v2-proposal.1` | Six server-graded claims |
| 2 | `t11v2-visual` | عيون المحقق | `t11-v2-proposal.1` | Six server-graded claims |
| 3 | `t11v2-numbers` | لغز الأرقام | `t11-v2-proposal.1` | Six server-graded claims |
| 4 | `t11v2-secret` | السر الأخير | `t11-v2-proposal.1` | Opens after the three stations are complete; no quiz or mastery |

Students may investigate the first three stations in any order, as in the supplied preview. Each claim starts as a prepared example, then the student explicitly reveals the evidence with **بتحقّق بنفسي** and submits a judgment. The science station also offers **أحتاج دليل أكثر**. Correct answers receive the authored explanation; incorrect answers receive a retry prompt without the answer. The six numerical interactions are real DOM/SVG controls and do not independently add points. The final message is server-unlocked, unscored, and does not award mastery.

## T03 persistence and authorization

The implementation reuses classroom-scoped `LessonProgress` and append-only `ActivityAttempt`; it adds no tables or migration. Student identity comes from T01 `principal()`. All progress queries include the active school, classroom, and membership scope. Teacher sessions cannot call these student routes. Attempts record the version, world, lesson, activity, objective IDs, item ID, submitted judgment, server correctness, attempt number, first-attempt status, duration from evidence reveal, independent-assessment classification, and server timestamp. Reveal and advance events are also persisted. Repeated event IDs are idempotent, stale revisions fail, and resume uses the saved server state.

The private answer key, rationales, and source references stay in `curriculum/drafts/t11-world4/LABNA_T11_World4_Pack/content.v2.json` on the backend. The React bundle receives only the current claim, option labels, and revealed evidence. Artwork filenames in `apps/student/hybrid/assets/t11/` are neutral; the app maps stable scenario IDs to those assets. No database URLs or keys are bundled.

The original V1 lesson IDs and records (`underwater`, `space`, `animal-museum`, `science-lab`, `secret-case`) are not rewritten, migrated, or graded as V2. T11 V2 uses separate lesson IDs and a draft release identifier. The V1 implementation under `apps/web/src/features/ai-detective/` was not modified. Its available local remote-tracking snapshot was `d76b3d7`; the sandbox denied `git fetch` because `.git/FETCH_HEAD` is read-only, so that snapshot could not be confirmed as the latest remote commit.

## Routes

All routes below are under `/v1/schools/{school_slug}/learning` and require a valid student session:

- `POST detective/v2/stations/{science|visual|numbers}` with `start`, `resume`, `reveal`, `answer`, or `next`.
- `GET detective/v2/stations/{science|visual|numbers}/result` returns persisted attempts and completion, with `mastery: null`.
- `POST detective/v2/secret` with `resume` or `open`; the server checks completion of all three station records before unlocking it.

Mutating station requests carry an opaque event UUID and current revision. An answer request carries only the selected public verdict ID. It never carries a grading key, source, score threshold, or client-computed correctness.

## Local rollout and review

The feature flag is `LUBNA_DETECTIVE_V2_STUDENT_FLOW=true`. FastAPI rejects this rollout unless its configured database host is loopback. The application is disabled by default. No Supabase URL, migration, or database change is used for this preview.

For a fresh local checkout, build the React hybrid bundle and Flutter web app using the commands in the handoff. Start FastAPI with `LUBNA_DATABASE_URL` pointing to a dedicated loopback database, a process-only `LUBNA_T01_SECRET_KEY`, `LUBNA_ALLOW_LOOPBACK_HTTP_COOKIE=true`, `LUBNA_DETECTIVE_V2_STUDENT_FLOW=true`, and `LUBNA_FLUTTER_WEB_DIR` pointing to `apps/student/build/web`. The integration test fixture and student password live only in ignored `backend/.venv/` files.

The authenticated browser check is `apps/student/hybrid/t11-v2-student-test.mjs`. Backend route tests are `backend/tests/test_detective_v2.py` and require `LUBNA_TEST_DATABASE_URL` to name a disposable loopback PostgreSQL database beginning with `lubna_test_`. The fixture applies and rolls back migrations there; never point it at Supabase or a persistent development database.

## Review items and limits

- `curriculum/drafts/t11-world4/mapping.v2.json` is explicitly draft. The changed human-judgment and evidence-sufficiency objectives need T11/T03/T15 review; the V1 evidence-selection/source-verification evidence is not considered equivalent and is not auto-converted.
- Existing teacher and classroom boundaries remain server-enforced. T16 teacher approval workflows are not implemented here; this V2 flow uses the preview's three independently selectable stations and server-gates only the final message on all three completions.
- No mastery threshold, Pixel Vision/other skill award, adaptive policy, T14 feature, or live AI is introduced.
- V2 is behind a loopback-only development flag until content, objective mapping, and progression policy are approved. Source links and scientific illustrations still need educator review.
- The React production build reports its existing large-bundle advisory; it succeeds. No unrelated world or T14 source was changed.
