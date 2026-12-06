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

V1 selects an existing fact scenario and approved story key. It remains the default and rollback path. V2 composes missions from model-proposed parameters that the server restricts to a trusted template and renders into question text. The provider proposes a bounded Arabic opening and mission phrase. The server supplies all task facts, distractors, scoring, and feedback.

Set `LUBNA_T15_GENERATION_VERSION=v2` in the local gitignored `.env` or deployment settings to enable V2, keeping the existing provider configuration. The other nine skills still use the authored bank in V2 mode. Timeouts, invalid proposals, and exhausted fact domains fall back to an unused authored mission at the same difficulty. When both sources are exhausted the API returns `no_fresh_assessment`. Resuming an assignment reuses its persisted question and rubric. Switch back to `v1` for new assignments without changing saved data.

The provider receives only a template domain, approved phrases, requested skill, difficulty and instructional action. Learner identities, schools, private performance histories, and open reflection text stay in LUBNA. Optional Arabic reflection feedback remains formative. Keep `LUBNA_T15_API_KEY` in a secret store or gitignored local `.env`. The project owner confirmed a successful local hosted V1 request using `gpt-4.1-mini`. This change was evaluated with mocks and local PostgreSQL. For version comparison, hosted setup and review criteria, see [T15 generation evaluation](T15_GENERATION_EVALUATION.md).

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

[T15 generation evaluation](T15_GENERATION_EVALUATION.md) provides the paired mock and explicitly capped hosted commands, report files, and Arabic mission review rubric. Mock evaluation measures technical pipeline behavior. Learner outcomes and calibration require separate evidence.
