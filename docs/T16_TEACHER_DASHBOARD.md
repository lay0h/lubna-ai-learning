# T16 Teacher Dashboard

The teacher uses the existing LABINA sign-in and classroom selector. The dashboard reports active student memberships, lesson completion, and assessment outcomes from the T01 and T03 records. The [team's T16 prototype and task](https://github.com/lay0h/lubna-ai-learning/issues/16) informed the classroom controls.

## Reporting

- The roster includes students with an active classroom membership and an enabled account.
- The Flutter dashboard has five RTL sections. The overview reports mean completion across the available curriculum, per-world completion and mastery coverage, pending requests, and a class progress wall.
- The support review count comes from distinct first independent responses with at least two errors within a lesson. Teachers can see the lesson and count on the student's progress panel.
- Independent accuracy uses each question's first graded independent response without recorded hints or assistance. Students and classes with no eligible responses show an empty value.
- Completion comes from `lesson_progress.completed`. The dashboard shows mastery only for finished lessons with an existing server-side mastery rule in their curriculum release. T15 can supply assessed mastery for other lessons when its interface is available.
- Reports contain learner display names, membership identifiers, and aggregate results. Student responses, assessment keys, interests, and avatar settings stay outside this API.

## API and migration

Requests use the existing T01 browser session cookie or native bearer credential. The server checks the teacher's role, school, and active classroom. To view another classroom, first use T01's `POST /v1/schools/{school_slug}/auth/session/classroom`.

| Method and path under `/v1/schools/{school_slug}/teacher/classrooms/{classroom_id}` | Purpose |
|---|---|
| `GET /dashboard` | Classroom summary, per-world rollup, roster, student and lesson results, assignable catalog, and controls |
| `PUT /bounds` | Save inclusive difficulty bounds, for example `{"minimum":1,"maximum":3}` |
| `POST /assignments` | Assign a lesson, for example `{"lesson_id":"ai-around-me","due_date":null}` |
| `POST /approvals/{approval_id}/decision` | Save a decision using `decision`, a UUID `decision_id`, and an optional `note` |

Migration `0008_t16` adds `lubna.teacher_events` after `0007_t03`. This table uses forced RLS and grants the application role read and insert access only. The first deployment should verify the runtime role matches the role in the existing `preview_only_delete_guard` policy. Classroom summaries from existing T01 and T03 tables remain available before the migration. In that state the UI marks the write controls as unavailable.

## Cross-track integration

- T13 needs to produce authorized progression requests and consume recorded classroom bounds and teacher decisions. This slice includes persistence and an auditable decision flow. The local review uses a synthetic request. Existing student transition locks remain in effect until the producer and progression consumer are connected.
- T15 owns mastery evidence beyond the curriculum's existing server-side rules. T17 can consume authorized aggregates when its reporting contract is agreed.
- Assignments are stored for teachers. A student-facing assignment inbox is pending.
