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

Migration `0008_t16` adds `lubna.teacher_events` after `0007_t03`. The table uses forced RLS and grants the application role read and insert access only. The first deployment should verify the runtime role matches the role in the existing `preview_only_delete_guard` policy. Classroom summaries from existing T01 and T03 tables remain available before the migration. In that state the UI marks the write controls as unavailable.

## World progression

Migration `0011_t16` follows `0010_t15` and extends the existing T16 ledger. Apply it through the migration connection before enabling the classroom flow. It adds scoped RLS policies and uniqueness constraints for one request per membership and destination world and one decision per request. Existing level requests, bounds, assignments, and history keep their current format. A downgrade with recorded world events requires a history-preserving recovery plan.

- In the integrated classroom journey (`LUBNA_DISCOVERY_STUDENT_FLOW=true`), Discovery is open first. The same persisted station completions award the existing collectible and enqueue the next-world request. The final world has no successor. The first map load after an upgrade also reconciles eligible completions already on record.
- Once eligible, a student sees «بانتظار موافقة المعلم» on the next world. The map checks for a decision while open. Approval unlocks the world for the current membership only. Rejection remains in history and leaves the world locked. Replay and reopening the map leave the original decision in place. The lesson APIs enforce the same rules on direct entry and resume.
- The existing queue shows the world transition, the completed station count, and any available estimates from the student's existing T15 evidence. World requests use the same decision endpoint with `scope: "world"`. Adaptive difficulty bounds still govern level decisions independently. Lesson prerequisites and assessment rules are unchanged.
- Full Journey Preview and standalone reference activities keep their development behavior. T07, T08, and the Vision Explorer Mission still require the isolated preview. A normal classroom needs those required Vision stations released before a student can finish that world's existing collectible requirements and request the Language Lab.

Run the classroom setup with a disposable database at `0011_t16`. From `apps/student/hybrid`, set `LABNA_ASSESSMENT_FIXTURE` to the ignored synthetic classroom fixture and run `node assessment-browser-test.mjs`. It defaults to the local approval review at `http://127.0.0.1:8020/`.

The local upgrade preserved the existing synthetic accounts. The signed-in Edge test completed Discovery, verified the collectible and pending state, approved the request in the Flutter dashboard, and opened Vision without a student reload. The PostgreSQL suite also verified all four boundaries, repeat requests, rejection, and classroom and membership isolation.

## Cross-track integration

- The world gate consumes T16 decisions. The separate T13 difficulty-level recommendation and approval workflow retains its existing scope and policy.
- T15 owns mastery evidence beyond the curriculum's existing server-side rules. T17 can consume authorized aggregates when its reporting contract is agreed.
- Assignments are stored for teachers. A student-facing assignment inbox is pending.
