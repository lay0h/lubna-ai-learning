# T15 micro-challenges and mastery assessment

This branch is stacked on T13 PR #22 at `cddf2e8`. T13 includes the required T01 and T03 code. The existing T03/T01 lesson and access flows retain ownership of progression, authentication, and classroom membership.

## Play and reproduce

Start the PostgreSQL-backed API as described in [backend setup](../backend/README.md). Run `cd backend && uv sync --locked --python 3.13 && uv run --locked alembic upgrade head` after setting the backend database URLs and session secret. In the existing student app, use the hybrid build described in [T03 Hybrid Prototype](T03_HYBRID_PROTOTYPE.md). Sign in as an enrolled test student.

- Open Visual Intelligence and try the existing RGB lesson. In the same lesson shell, choose **توازن الصور** under **مهمّة مع لُبنى**. The classifier results and datasets are illustrative. No trained T07/T08 model is called.
- **Student A** opens the independent mission, chooses an incorrect dataset, sees a corrective explanation, and takes a guided follow-up with an optional hint. A correct guided answer prompts a fresh check. Completing that distinct check updates class-balance mastery.
- **Student B** uses a different student session and answers two distinct level-1 checks correctly. At the default classroom ceiling of 2, a harder task asks for a decision and the evidence that supports it. If the classroom ceiling is 1, the next check stays at 1.
- In Discover AI the missions appear in the published activity, and the other three lab hubs present supplemental missions while their full T03 lessons are pending. Supplemental missions neither start locked lessons nor produce lesson completion or teacher approval.
- `LUBNA_T15_PROVIDER=bank` runs the authored bank alone. `mock` runs deterministic structured generation. `hosted` without a key uses the verified bank and marks the response as a fallback. A network interruption to the school API leaves the user's inputs available to retry while the screen is open. A hosted-provider outage still allows online server grading against the fallback bank.

## Skills, rubrics, and generation

The published T15 supplemental bank uses all 14 stable T13 skill IDs across the five release-1.0.0 worlds. It contains 60 authored fact scenarios. Three versioned template roles per lab provide guided practice, independent checks and follow-ups. Difficulty moves from identifying a decision, to applying it with evidence, to selecting a verification step. Input modes include single selection, two-clue selection, and number entry. The primary CV flow assembles a different dataset after each served challenge. These bands are internal LUBNA levels rather than certified UNESCO alignment.

T13 chooses the instructional action and difficulty. T15 may add initial optional guided practice, but it does not escalate difficulty or alter unlocks. T13 requires the two latest successful independent observations to be at the difficulty being advanced. A correct retry following a mistake does not cancel the need for support. Each fingerprint uses a canonical skill and scenario ID across presentation, role, difficulty and template version. Rewording, reshuffling options or revising a rubric never creates new evidence eligibility. Keep scenario IDs unchanged when updating wording. For supervised content additions, use a new ID only when the relevant facts actually change.

Provider responses consist of a verified scenario ID, approved story key, and a checkable answer. They can assemble a new mission from those components. The CV generator also offers four distinct numeric dataset compositions with server-computed answers, including when the authored bank is exhausted. Arbitrary provider prose and provider-authored answer keys never reach a learner. Bounds, versioned content, option consistency, canonical fingerprints and server keys are controlled locally. Hosted rejection, timeouts, unavailable keys and bad JSON fall back to an unused authored mission at the same difficulty. When both appropriate generation and fallback are unavailable, the response is `no_fresh_assessment`. Persisted assignments act as the durable per-learner content cache. The system does not call the model again when resuming one.

Use deployment secrets or a gitignored local `.env` to configure the provider:

```dotenv
LUBNA_T15_PROVIDER=hosted
LUBNA_T15_URL=https://api.openai.com/v1/chat/completions
LUBNA_T15_MODEL=gpt-4.1-mini
LUBNA_T15_API_KEY=
```

Set the last value through the secret store. The OpenAI-compatible endpoint and model are configurable. The provider receives only the approved public task and closed variant choices, never a learner name, school, private history, or reflection text. Optional Arabic reflection feedback chooses an approved formative coaching prompt. Only a keyed replay digest and the feedback are stored. No hosted provider call was verified on this branch.

## API and provenance

Use the existing T01 student session. Paths are relative to `/v1/schools/{slug}/learning`.

| Request | Behavior |
| --- | --- |
| `POST /micro/skills/t13-class-balance/next` with `{"practice":false,"interest":"football"}` | Serve or resume an assignment using its public payload. |
| `GET /micro/skills/t13-class-balance/current` | Resume the same assignment, saved hint and last feedback. |
| `POST /micro/assignments/{id}/attempts` with `{"event":"<uuid>","answers":{"decision":"o0"}}` | Return a scored result and T13 recommendation. Use actual option IDs for the assigned parts. |
| `POST /micro/assignments/{id}/hints` with `{"event":"<uuid>"}` | Reveal a hint only for guided mode. |
| `POST /micro/assignments/{id}/reflection` with `{"event":"<uuid>","text":"اخترت المثال من الدليل"}` | Return coaching feedback outside BKT. |
| `POST /micro/skills/t13-class-balance/next` with `{"after":"<id>"}` | Request a distinct follow-up after an attempt. Retrying with the same predecessor resumes its successor. |
| `GET /adaptive/skills/t13-class-balance` | Read the student's combined, scoped T03/T15 skill estimate. |

For example, a correct first unassisted objective response can return `{"score":1,"maximum":1,"evidence_kind":"independent","independent_observations":1}` among its fields. A 1-of-2 response is stored as partial credit and is formative. Under rubric `t15-objective-parts:1`, only an eligible first independent response with zero or full objective credit can yield a binary BKT observation. At all times curriculum unlock remains teacher-controlled.

The migration records membership/classroom scope, assignment ID, content fingerprint, curriculum/template/rubric versions, source/model/prompt version, validation outcome, and the policy/action snapshot at serving. An outcome records server time, attempts/hints, partial score, evidence kind, and versions. The existing database session scopes rows to the school. T15 adds three-key membership ownership checks, foreign keys, row-level security, and a per-membership transaction lock. Identical events are replay-safe, and a conflicting event ID is rejected. T13 consumes the canonical T15 projection. No second mastery table exists.

T16/T17 can use the persisted assignment/event relationship under an authorized teacher scope to aggregate attempts, hint counts, score parts, phase, and rubric/provenance. The branch exposes no teacher route. T16 owns approved teacher access and major unlocks. T03 owners should confirm placements when more official lessons land. Lab owners should review Arabic, precise objective fit, original evidence and rubrics, and align any local IDs before integrating. T07/T08 can replace illustration data through a separate explicit reviewed adapter. T13 owners should review the same-difficulty requirement and partial-credit exclusion with curriculum owners.

## Tests and evaluation

```bash
cd backend
LUBNA_TEST_DATABASE_URL=postgresql://YOUR_LOCAL_ROLE@127.0.0.1:5432/lubna_test_t15 uv run --locked pytest -q
uv run --locked python ../notebooks/t15_evaluate_generation.py
```

From `apps/student/hybrid`, run `npm ci` and `npm run build`. In a separate terminal, serve `dist` on `127.0.0.1:4391` using `python -m http.server 4391 -b 127.0.0.1 -d dist`. Set `CHROMIUM_PATH` to a working headless Chromium executable and run `npm run test:micro`. This browser test uses a stub Flutter message host. The backend suite uses a real API session, Alembic and disposable PostgreSQL. Native Flutter/device behavior still needs verification.

The evaluation script checks 126 matrix cells (14 skills × 3 roles × 3 difficulty bands), schema acceptance, deterministic answer keys, scope matching, fallback, and median per-sample duration. It also drains the bank to check per-learner freshness. A mock success measures technical pipeline behavior only. Once approved credentials and cost allowance exist, `--hosted` makes a paid request for each cell. The current script does not collect provider token or cost figures.

Review sample output such as the class-balance decision about 12 ball examples and 2 bag examples, the library-hours evidence task, and the prompt context task with a lab owner. Check correct Arabic phrasing for ages 9–12, the objective mapping and difficulty, whether each question's facts support one defensible key, accessibility, and whether a follow-up really changes the facts. The examples are authored for review. No external educational review, live generation performance, model calibration or learner effectiveness is asserted.
