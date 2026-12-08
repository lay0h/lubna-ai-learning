# Discovery student flow and evidence

The local student build enables `LUBNA_DISCOVERY_STUDENT_FLOW=true` on the existing FastAPI service. Open [LABNA on loopback](http://127.0.0.1:8770/), sign in as a student and select **عالم الاكتشاف**. Enter through the ordinary roadmap nodes. Each later Discovery lesson requires completion of its predecessors. Existing authored approval gates still call the T03 gate. The activities themselves do not grant mastery, teacher approval, badges or world unlock decisions. The current manifests and T16 integration do not supply a signed teacher approval decision.

Developer Preview uses its separate flag, URL namespace and local store. The normal route never reads that store. The local rollout requires a loopback database, while the student flow still enforces the usual authenticated student membership. No published manifest or shared database was migrated.

## Storage and contracts

| Existing T03 storage | Existing fields and behavior | Added or reused for short Discovery |
| --- | --- | --- |
| `lesson_progress` | School, classroom and membership foreign keys, lesson, release, scene, revision, completion and update time | Migration `0006_t03` adds private JSONB `visual_plan`. It pins the active run, activity version, assigned questions, shuffled options, current stage and time of the last accepted stage transition. Prior attempt events remain in their original rows. |
| `activity_attempts` | School, progress, activity, item, event ID, JSON response, correctness and timestamp | Reuses the same append-only table with a versioned response envelope. Correctness is nullable for ungraded navigation, assignment and explanation events. Each multi-card submission gets a separate row per card. Explorer action and reason are separate linked events with the same question and run. |
| `activity_hints` | Explicit reveals linked to a progress row, item and timestamp | Existing routes retain it. Short Discovery has no hints during its challenge. Practice records feedback available to a retry and optional authored explanation disclosure. |

Student identity is the classroom membership on the parent record, joined through the existing school/classroom/membership relationship. The event envelope carries world, lesson, question, pinned curriculum and question versions, objective, subskill when applicable, stable response, correctness, per-item attempt number, elapsed response time, assistance and timestamp. Elapsed time is a server observation from the preceding accepted transition and may include idle time. Teaching checkpoints and interest selections are ungraded. The four short lessons have no separate formative quiz. The contract recognizes that activity type without inventing evidence for it.

Event UUIDs and progress revisions are checked under a database row lock. Replaying an identical submission does not append more evidence. A conflicting UUID is rejected. Starting a fresh run preserves history. DA-04 excludes all previously assigned item IDs recorded in the real student ledger. Exposure is recorded at assignment, including unfinished attempts. Preview exposure is independent. The migration's downgrade refuses to discard pinned work and needs an authorized evidence-retention plan once student records exist.

## Anonymized evidence examples

These records illustrate projected fields using synthetic membership aliases, shortened IDs and illustrative timing. The actual row stores the full envelope and a UTC timestamp.

In the local browser run, the synthetic student's second DA-01 practice submission stored a correct response for `da01-v-practice-record` and an incorrect response for `da01-v-practice-draw`. Both rows retained attempt number 2, assistance `prior_practice_feedback`, and the 27,499 ms elapsed time for the shared six-card submission.

| Student | Lesson / question | Evidence | Result |
| --- | --- | --- | --- |
| Student A | ai-around-me / da01-v-practice-lamp | DA-01, programming, visual.1, practice, attempt 2, selected false, prior practice feedback, 4.2 s | Correct with assistance. Zero hints. |
| Student A | explorer-challenge / item E | DA-04, authored subskill, visual.1, independent assessment, action then reason, each retained as an immutable option ID event | Server stores correctness per event. Public student history omits both answers and scoring. |
| Student A | responsible-ai / practice explanation | DA-03, visual.1, practice, authored explanation disclosure | Ungraded. Retried answers can be distinguished from first submissions. |

## Consumer boundaries

- **T15** can use the private `export_events` projection with an approved service identity. Group by membership, objective, subskill, run, and item. Pair Explorer action with reason. Evaluate approved rubric criteria only after independence and coverage review. No mastery rule was added.
- **T13** can group unconfirmed incorrect-response signals across distinct items and distinguish practice feedback from independent assessment. No diagnosis or recommendation is made by this implementation.
- **T04** should receive a separately approved minimal concept and support projection outside assessment. Never pass membership IDs, protected responses or assessment text into tutor or RAG context. No tutor integration or retrieval index was changed.
- **T16** can later display completion and approved outcomes through an authorized classroom read path. Teacher approval and student evidence remain separate. The current student evidence endpoint redacts independent answers and scoring. The private projection is not an HTTP endpoint.

The independent flag means a response had no recorded assistance in that assessment. Use the attempt and session numbers to distinguish first responses from repeats before treating either as independent evidence for a future rubric. Existing T03 RLS remains school-scoped. The API also enforces the authenticated classroom membership on every Discovery request.

## Local verification commands

Apply migration `0006_t03` only to the disposable or dedicated local database. Start the normal web build with `T03_HYBRID=true` and the server with `LUBNA_DISCOVERY_STUDENT_FLOW=true`. The [local preview instructions](DISCOVERY_LOCAL_PREVIEW.md) describe the build and loopback server. The optional preview flags remain independent.

- From backend, run `python -m pytest -q tests/test_discovery_student.py tests/test_discovery_preview.py tests/test_learning.py` against a disposable loopback test database.
- From apps/student/hybrid, run `node discovery-student-test.mjs` with `LABNA_DISCOVERY_FIXTURE` pointing to a fresh synthetic student fixture whose onboarding is complete. The browser goes through the real roadmap, checks prerequisite denial, closes and resumes DA-01, retries practice, requests the DA-03 explanation, and submits all Explorer action/reason pairs. It checks the redacted evidence API after completing each stage.

The disposable PostgreSQL suite passed all 16 targeted tests. The final database metadata additions passed a focused rerun. Curriculum validation, the React production build, the Flutter web build, and focused Flutter analysis also passed.

The signed-in Edge browser test passed all four lessons at an 820 × 1180 viewport. A direct query of the local PostgreSQL database confirmed completed progress and 58 total evidence rows for the synthetic student (DA-01 20, DA-02 12, DA-03 12, DA-04 14). DA-04 persisted 12 separately scored responses across its six action-and-reason pairs. The authenticated student evidence API withheld independent responses and correctness. Physical-device testing remains open.
