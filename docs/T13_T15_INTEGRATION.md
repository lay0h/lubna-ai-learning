# T13 and T15 integration

The working branch is based on local recovery commit `091f9af`, tagged `recovery/pre-t13-t15-2026-12-08`. T13's estimator and policy were taken from PR #22 at `cddf2e8`. T15's bank, grading, generation and reusable activity were taken from PR #24 at `a00bf95`. The shared T03 evidence adapter was reviewed against the release candidate at `b8cd514`. The branch keeps its own application entry points, navigation and migration chain. [T13 PR](https://github.com/lay0h/lubna-ai-learning/pull/22) · [T15 PR](https://github.com/lay0h/lubna-ai-learning/pull/24) · [Release candidate](https://github.com/lay0h/lubna-ai-learning/tree/b8cd5148457793ccc8d9f9958d76f2b9944c3286)

## Student and teacher behavior

- Regular classroom students can open «تحديات إضافية» from the existing map. The 14 skill entries are grouped by the existing five worlds. The optional route uses the saved avatar and the Flutter session bridge. Reopening a skill restores its current assignment and submitted feedback.
- The server grades answers and records immutable events. Independent first submissions with binary objective outcomes can update the provisional Bayesian Knowledge Tracing estimate. Guided work, hints, retries, partial credit and reflections do not count as independent observations. The original T03 approved reference evidence is projected via the shared evidence reader.
- The student's latest teacher-set classroom bounds determine difficulty. A saved sports interest can select the authored football theme. Students can also choose one of the supported themes. The bank and verified fallback remain available without a provider.
- The existing teacher dashboard shows the same skill estimate with the count of independent observations in the selected learner's detail. Estimates are separate from lesson completion and recorded mastery. The existing teacher assignment, approval and decision-history flows retain authority over curriculum progression.
- The dedicated Full Journey Preview keeps its existing synthetic isolation and T14 camera workflow. T15 is available in classroom mode after its migration.

## Database and API

`0010_t15` follows `0009_t07_t08`. It creates `lubna.micro_assignments` and `lubna.micro_events`. Scoped foreign keys and draft-independent fingerprints preserve isolation and replay safety. Both tables force RLS. The runtime role receives scoped reads and inserts. The migration also allows students to read their own classroom's bounds events while keeping teacher decisions inside the existing teacher policy.

The configured Supabase project was inspected in a TLS-verified read-only transaction and currently reports `0007_t03`. The forward path is `0008_t16` → `0009_t07_t08` → `0010_t15`. Apply these after team review and a verified recovery point using the existing migration connection. The disposable upgrade test compared existing account, membership, profile, enrollment, checkpoint and attempt rows before and after this sequence. The live Supabase project was left at its existing revision.

All routes below use the existing T01 browser cookie or bearer session under `/v1/schools/{school_slug}`.

| Route | Purpose |
| --- | --- |
| `GET /learning/worlds` | Reports `microAvailable` in classroom mode when the new schema is installed. |
| `GET /learning/adaptive/skills/{skill_id}` | Reports the versioned estimate, independent observation count and bounded recommendation. |
| `POST /learning/micro/skills/{skill_id}/next` | Resumes the current assignment or serves a fresh one using the optional `after`, `practice` and `interest` fields. |
| `GET /learning/micro/skills/{skill_id}/current` | Reads the student's assignment and saved feedback. |
| `POST /learning/micro/assignments/{id}/attempts` | Accepts a UUID event and response option IDs. Grades on the server and returns feedback. |
| `POST /learning/micro/assignments/{id}/hints` | Reveals an allowed guided-practice hint. |
| `POST /learning/micro/assignments/{id}/reflection` | Returns formative feedback while retaining a replay digest instead of reflection text. |
| `GET /teacher/classrooms/{id}/dashboard` | Adds per-student `assessment_skills` metadata to the existing scoped response. |

## Local verification

Use the classroom startup in [the stable checkpoint guide](STABLE_CHECKPOINT.md) with a disposable, migrated database. The default generator serves the authored bank. Set `LUBNA_T15_GENERATION_VERSION=v2` and `LUBNA_T15_PROVIDER=mock` for offline V2 verification. V2 uses approved parameter rules for its supported skills, with a verified bank fallback. Hosted generation and human review of generated questions remain separate rollout checks.

For the signed-in Edge check, set `LABNA_ASSESSMENT_FIXTURE` to an ignored synthetic classroom fixture with the seed's enrollment code and teacher credentials. From `apps/student/hybrid`, run `node assessment-browser-test.mjs`. It defaults to `http://127.0.0.1:8020/` and exercises enrollment, question submission, resume, and the [T16 world approval integration](T16_TEACHER_DASHBOARD.md#world-progression) on `0011_t16`.

Verification on the integrated branch passed 293 backend tests, 23 Flutter tests, Flutter analysis and five hybrid viewport checks. Two opt-in Flutter live tests were skipped in the standard run. The signed-in preview exercised the starting experience in every world, the authenticated local RAG endpoint, and T14 camera permission and lesson lifecycle with a synthetic camera source. The classroom browser test exercised submitting and reopening an assessment through Flutter and React. The teacher widget verified the learner's estimates alongside the existing recorded-mastery view.
