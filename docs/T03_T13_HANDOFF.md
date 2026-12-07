# T03 handoff to T13 Adaptive Learning

This handoff is published on `feature/t03-curriculum-lesson-engine`. That branch runs the original DA-01 and T06 Colour Lab with schema revision `0005_t03`. The shared reader also recognizes the five-world evidence formats from the [Full Journey Preview development branch](https://github.com/lay0h/lubna-ai-learning/tree/feature/full-journey-preview). The later lesson producers and curriculum assets remain on that branch. T03 supplies curriculum identity, persisted history and a read-only integration point. T13 owns adaptive policy, estimates, recommendation delivery and rollout.

Sources reviewed include [T03 Issue #3](https://github.com/lay0h/lubna-ai-learning/issues/3), [T13 Issue #13](https://github.com/lay0h/lubna-ai-learning/issues/13), [T15 Issue #15](https://github.com/lay0h/lubna-ai-learning/issues/15), [T16 Issue #16](https://github.com/lay0h/lubna-ai-learning/issues/16), [T18 Issue #18](https://github.com/lay0h/lubna-ai-learning/issues/18), [system architecture](SYSTEM_ARCHITECTURE.md), [API contracts](API_CONTRACTS.md), [database schema](DATABASE_SCHEMA.md), [Discovery evidence on the preview branch](https://github.com/lay0h/lubna-ai-learning/blob/feature/full-journey-preview/docs/DISCOVERY_STUDENT_EVIDENCE.md), and the [T13 implementation branch](https://github.com/lay0h/lubna-ai-learning/tree/feature/t13-adaptive-learning). The T13 branch already has a student endpoint, version 1 `LearningEvidence`, a two-activity reader, BKT and a separate recommendation policy. This branch supplies its replacement data source.

## 1. Dependency audit

| T13 dependency | Before this handoff | Available now |
| --- | --- | --- |
| Versioned world, lesson, activity, objective and question identity | **Implemented.** Current learning routes persist stable IDs. Short Discovery pins a separate content version in its event payload. | The registry joins existing IDs by lesson, activity, database release and content version. Unknown versions are counted and excluded from the projection. |
| Skills, objective relationships, rubric version, difficulty and assessable tasks | **Partial.** Two skills mapped in T13. Other worlds have authored objectives and grading, with uneven difficulty and rubric metadata. | T03 maps every currently playable station. It reuses authored rubrics and otherwise supplies a versioned scoring identifier. Difficulty is a known value for the original references and identical RGB practice items. Other bands remain unset for educator/T15 review. |
| Attempt history, errors, hints, timings and resume | **Implemented in storage, partial as a common read model.** Activity producers use different JSON fields. T13 reads the two original activities. | One membership-scoped snapshot normalizes graded and ungraded events, explicit hints, observed duration, exposures and progress. Historical rows and current writers remain the source. |
| Idempotent evidence and first-response distinction | **Implemented** in T03 writers using progress revision and scoped event ID. **Partial** in older grading metadata. | IDs are namespaced by progress. The projection preserves retries and downgrades helped or repeated responses to formative for T13. Ungraded records never produce a binary observation. |
| Server-side evidence retrieval | **Partial.** Original result, Discovery, Detective and Prompt routes expose different self-scoped results. T13's branch reads PostgreSQL directly for two activities. | `read_student_evidence` returns a common private snapshot covering all five worlds. A direct compatibility method supplies the field names of T13's existing version 1 model. |
| Recommendation input, output and consumption | **Partial.** T13 already defines and serves its recommendation DTO on its feature branch. T03 has no consumer seam. | T03 provides an in-process input and a validator for that same response, with teacher bounds, prior exposure, and a server-provided item allowlist. Ordinary lesson entry and assessment assignment remain authoritative. |
| Isolated synthetic examples and integration tests | **Partial.** Original T03 and T13 tests have synthetic examples for their own slices. | The handoff fixture covers five labs, unassisted and assisted activity, an ungraded event, and a cold-start student. The T03 suite exercises the existing HTTP write path and the new reader together. |
| School, classroom, role and preview isolation | **Implemented.** Existing T01 authentication, school RLS and scoped T03 routes. | The projection uses the same T01 principal and applies all three membership predicates. Full Journey Preview is excluded, including its dedicated school. No migration, policy or grant change is required. |
| Mastery estimation, recommendations, difficulty ownership and major approval | **Outside T03.** T13 has a provisional implementation on its feature branch. T15/T16 owns assessment approval and teacher controls. | The hook reports advice only. Current T03 completion and approval gates keep their existing meaning. |

## 2. Storage and field definitions

| Storage | Relevant columns |
| --- | --- |
| `lubna.lesson_progress` | UUID `id`, `school_id`, `classroom_id`, `membership_id`. Lesson and release keys, scene checkpoint, revision, completion boolean and timezone-aware update time. One row per school, membership and lesson. Full Journey Preview adds a private JSONB `visual_plan`. |
| `lubna.activity_attempts` | Composite primary key `(progress_id, event_id)`, school ID, activity and item keys, private JSONB `response`, server grade `correct` and timezone-aware `created_at`. Distinct accepted submissions remain distinct rows. The later preview schema also allows null grades. |
| `lubna.activity_hints` | Composite primary key `(progress_id, event_id)`, school ID, item key, zero-based hint index and timezone-aware `created_at`. Some activities record inline assistance on attempt events. |

The reader uses the tables from Alembic revisions `0004_t03` and `0005_t03` and also supports the later preview ledger through `0007_t03`. It needs the existing runtime read privileges. PostgreSQL RLS enforces school scope, while the query also binds classroom and membership. It reads progress, hints and attempts in a single statement so each projection uses one database snapshot.

The [Python evidence schema](../backend/app/services/t03_evidence.py) uses snake_case to match the existing T13 contract.

| Projection field | Meaning |
| --- | --- |
| `schema_version`, `membership_id` | Envelope version 1 and the authenticated student's pseudonymous membership UUID. The UUID is stable within that membership and is scoped by its school and classroom in storage. Keep it within approved backend consumers. |
| `progress` | `lesson_id`, `progress_release`, `checkpoint`, `revision`, `lesson_completed`, and `updated_at`. Completion records can exist without an assessment. No progress field grants mastery or approval. |
| `events[].event_id`, `timestamp` | `t03:{progress_uuid}:{event_uuid}` and the timezone-aware database timestamp. Order equal timestamps by event ID for deterministic replay. Explicit hints at a tie count as preceding the attempt. |
| `lab_id`, `lesson_id`, `activity_id`, `challenge_id` | Runtime world, station and activity IDs. Challenge ID is `{lesson_id}:{item_id}` and stays stable across retry and resume. The event ID, rather than the challenge ID, distinguishes submissions. |
| `curriculum_version`, `question_version`, `rubric_version` | Pinned curriculum content version, the stored question version when recorded, and a scoring identifier. Values starting with `t03:` identify the existing scoring code and pinned content. They do not certify a T15 rubric. |
| `objective_id`, `objective_ids`, `skill_id`, `subskill_id` | Primary assessed objective, related mapped objectives for the event, stable skill and optional authored subskill. A grade belongs to the primary objective. For example, a Detective verdict does not independently grade numeric verification and overall claim judgment. |
| `difficulty` | Nullable integer from 1 to 3. The legacy DA-01 and RGB reference mappings use T13's level 1. The same RGB colour targets retain that designation in VI-01. Unknown difficulty stays null. |
| `activity_type`, `evidence_kind`, `correct` | Authored teaching, practice, formative or independent assessment context, or `unclassified` if absent. The normalized evidence kind is `independent`, `formative` or `ungraded`. Correctness is binary when graded and null otherwise. There is no partial-credit score in these producers. |
| `attempt_index`, `hints_used`, `assistance` | One-based per-item attempt index where available. The hint count considers only reveals up to the event and reconciles the stored count with explicit hint rows. Assistance includes known authored hints, explanations and prior feedback. |
| `response_duration_ms`, `part`, `run` | Nullable server-observed elapsed milliseconds, optional response part and run number when the writer recorded them. Duration can include idle time. DA-04 action and reason are separate records for one challenge, grouped by run and challenge ID. |
| `hints`, `exposed_challenge_ids`, `unmapped_event_count` | Explicit hint IDs, item, index and timestamp, without hint text. The exclusion list combines graded challenges and stored assignment IDs. Exposure recorded by a producer is preserved even when the student has not yet answered. Unrecognized version and activity pairs increment the count. |

The [skill catalog](../backend/app/services/t03_skill_catalog.py) covers short DA-01 through DA-04, original DA-01, original Colour Lab and VI-01, LL-01 through LL-05, the three Detective investigations and the five Prompt Lab stations. It also recognizes ungraded journey entry and the Detective closing. Language objective IDs are namespaced when packs reuse a key. Provisional aliases map context meaning, next-word prediction, claim status and missing prompt context to the corresponding T13 proposals. The aliases and any broader curriculum equivalence need owner review.

The reader exposes structured metadata and binary outcomes to trusted backend code. It excludes raw responses, answer keys, target values, question wording, private plans, account IDs, names and profile interests. Previous student endpoint redaction remains in effect. Keep even pseudonymous evidence out of tutor and RAG inputs.

## 3. APIs and examples

### Shared server interfaces

| API | Input | Result |
| --- | --- | --- |
| `read_student_evidence(db, student)` | Existing request session and freshly authenticated T01 student `Principal` | `EvidenceSnapshot` for that membership. Empty events indicate cold start. Preview and non-student principals are denied. |
| `LearningEvent.t13_v1()` | One trusted projected event | Keyword arguments for T13's existing `LearningEvidence` or `None` if required metadata or a server grade is missing. |
| `recommendation_for_student(db, student, *, skill_id, minimum, maximum, provider, allowed_items=None)` | Student, server-configured teacher bounds, trusted provider and optional server-verified item IDs mapped to challenge IDs | Validated `RecommendationResult` or `None`. The provider receives `RecommendationInput` with the skill, bounds, scoped history and prior exposure. Missing provider, malformed response, wrong skill, or out-of-bound difficulty yields no advice. An unverified or exposed item is omitted. |

Example server request in a handler using the existing T01 school and token dependencies:

```python
from app.api.learning import principal
from app.services.t03_evidence import read_student_evidence
from app.services.adaptive_learning import LearningEvidence

with db.begin():
    student = principal(db, school_slug, token)
    snapshot = read_student_evidence(db, student)
    skill_events = [
        LearningEvidence(**kwargs)
        for event in snapshot.events
        if event.skill_id == "DA-01" and (kwargs := event.t13_v1()) is not None
    ]
```

`app.services.adaptive_learning` is supplied by the T13 branch. Call the hook within a T01 request transaction and pass a serialization of the T13 result, such as `AdaptiveResult.model_dump()`. Provide candidate item IDs only after checking the active route, lesson, pinned version, difficulty and access. A validated suggestion still goes through ordinary T03 navigation and assignment. Use the recommendation text as optional support outside independent assessment.

### Existing HTTP APIs

Browser requests use the existing same-origin session cookie. Native or local API clients use the existing T01 bearer session.

| Request | Response |
| --- | --- |
| `GET /v1/schools/{school_slug}/learning/worlds` | Catalog, playable states and lock reasons. Use this existing source for frontend availability. |
| `GET /v1/schools/{school_slug}/learning/progress/{id}/result` | Original activity result v1. Includes `activityCompleted`, `lessonCompleted`, `mastery`, attempts and hints for supported progress. |
| `GET /v1/schools/{school_slug}/learning/discovery/v1/{stage}/evidence` | Student-facing Discovery evidence v2 on the Full Journey Preview branch. Independent question identifiers, selected responses and grades remain redacted. |
| `GET /v1/schools/{school_slug}/learning/detective/v2/stations/{stage}/result` | Station result on the Full Journey Preview branch when the Detective rollout is enabled. |
| `GET /v1/schools/{school_slug}/learning/prompt-lab/v2/stations/{stage}/result` | Station result on the Full Journey Preview branch when the Prompt Lab rollout is enabled. |
| `GET /v1/schools/{school_slug}/learning/adaptive/skills/{skill_id}` | T13's existing student advisory endpoint on its feature branch. T13 can keep this route and use the shared backend reader. |

Example request once the T13 branch endpoint is mounted and connected to the hook:

```http
GET /v1/schools/synthetic-alpha/learning/adaptive/skills/DA-01
Authorization: Bearer <synthetic-session-token>
```

Illustrative response using the T13 version 1 shape:

```json
{
  "schema_version": 1,
  "skill_id": "DA-01",
  "mastery_probability": 0.2,
  "independent_observations": 1,
  "parameter_version": "bkt-provisional-v1",
  "policy_version": "t13-policy-v1",
  "next_item_id": "light-switch",
  "recommendation": {
    "action": "independent_check",
    "reason": "fresh_evidence_needed",
    "difficulty": 1,
    "message_ar": "جرّب سؤالًا جديدًا.",
    "example_theme": null,
    "excluded_challenge_ids": ["ai-around-me:voice-assistant"],
    "approval_required_for_major_unlock": true,
    "curriculum_unlock_granted": false
  }
}
```

The sensitive snapshot is intentionally in-process. Its contract adds no public evidence download and needs no new credentials or cross-service grants.

## 4. Synthetic learning evidence

Load each entry in `snapshots` from [the JSON fixture](../backend/tests/fixtures/t03_t13_synthetic.json) with `EvidenceSnapshot.model_validate(raw)`. The fixture requires no database, remote services or app preview accounts. It includes a cold-start snapshot and an advisory output object. The `estimator_inputs` array also provides fully populated T13 v1 events from all five worlds with explicitly synthetic difficulty assignments. Parse those timestamps with `datetime.fromisoformat` before constructing `LearningEvidence`. The synthetic difficulties exercise the adapter and policy interfaces and are unsuitable for approving curriculum bands.

Excerpt from the evidence snapshot:

| Membership | Challenge | Skill | Attempt | Grade | Hints | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| Synthetic A | `ai-around-me:voice-assistant` | `DA-01` | 1 | Incorrect | 0 | Independent legacy reference |
| Synthetic A | `ai-around-me:voice-assistant` | `DA-01` | 2 | Correct | 1 | Formative retry |
| Synthetic A | `how-ai-sees:q-pixel` | `VI-01` | 1 | Correct | 0 | Formative, difficulty unset |
| Synthetic A | `context:synthetic-q1` | `t13-word-context` | 1 | Correct | 0 | Independent context, difficulty unset |
| Synthetic A | `t11v2-science:synthetic-q2` | `t13-claim-status` | 1 | Correct | 0 | Independent context, difficulty unset |
| Synthetic A | `refine-compare:synthetic-q3` | `PL-V2-REVISE` | 1 | Null | 0 | Ungraded writing choice |
| Synthetic B | None | None | None | None | None | Cold start |

## 5. Integration for the T13 owner

1. Import the handoff modules into the T13 integration branch when the team reviews this change. Keep T13's existing endpoint and replace `_scoped_evidence` and `_adapt_t03` with this reader and the compatibility conversion.
2. Filter by skill and consume the snapshot from a single request transaction. Use the provided stable event IDs for deduplication and `exposed_challenge_ids` as an additional exclusion when selecting an unseen question. Keep scope per membership. Establish a separate transfer policy before combining records across classroom memberships.
3. Start with the synthetic fixture for cold start, retry, duplicates, conflicting events and bounded advice. Accept known-version evidence only, keep ungraded and null-difficulty events available for review, and use T15-approved scoring when combining multipart work.
4. Call the recommendation hook with teacher limits from the trusted configuration or T16 service. Leave new-item selection to authorized T03 or T15 routes. Gate support outside independent assessment. Keep the current Flutter journey available regardless of whether a provider is configured.
5. Run the project backend suite against disposable loopback PostgreSQL. Run from `backend` with `LUBNA_TEST_DATABASE_URL` set to a fresh `lubna_test_…` database. For the preview branch, also supply the distinct restricted runtime role required by `0007_t03`.

```sh
uv run --locked pytest -q tests/test_t03_t13_handoff.py tests/test_learning.py
```

## 6. Remaining cross-track dependencies

- **T13** can develop independently now against the interface and fixtures. Its owner still needs to wire the reader into the feature branch, decide when to use evidence for the policy, persist profiles and recommendation history where required, and validate the fresh reassessment workflow with T15.
- **T15 and lab owners** review provisional skill aliases, difficulty coverage, rubric versions, semantic independence and treatment of action/reason, retries, assisted responses and partial scores. Every incomplete or future activity must register its metadata when its producer becomes available. The current catalog covers the playable implementations, including those flagged as local drafts.
- **T16** owns classroom bounds, durable approvals and teacher review. The current teacher gate remains in force. The T13 branch's configuration can exercise bounds in development.
- **T18** confirms shared retention, deployment review, scoped access for any future out-of-process consumer and end-to-end acceptance. Review full-history read performance once representative volumes are available. This handoff requires no additional migration or Supabase changes.

## 7. Verification

On the T03 branch, all 19 backend tests passed on disposable PostgreSQL 17 with migrations through `0005_t03`. The four handoff tests cover the original authenticated write path, attempts and hints, restricted-role RLS reads, classroom scope, teacher bounds, and synthetic records for later evidence mappings. The existing regression suite also verifies the two live reference activities. Ruff lint, formatting checks and `git diff --check` passed.

On Full Journey Preview, 21 focused tests and 10 preview tests passed before the backport. That run covered the later source mappings separately from the published T03 branch.
