# T16 — Teacher Dashboard & Approvals

Teacher-only classroom views and progression control (issue #16): classroom summaries, difficulty bounds, approval of major transitions with an auditable history, and lesson assignments.

## What the teacher sees

| Section | What it does |
|---|---|
| **طلبات تنتظر قرارك** (pending approvals) | Requests from T13 to move a student to a harder level, oldest first, with T13's explanation (for example «إتقان مرتفع في أسئلة مستقلة: تقدير الإتقان 97٪ بعد 5 أسئلة مستقلة»). Approve or reject, with an optional note. A request **above the classroom maximum** cannot be approved until the teacher raises the bounds, which is an explicit, audited step. |
| **ملخص الفصل** (classroom summary) | Per student: completed, mastered, and lessons completed but not mastered («قد يحتاج مساعدة في»), plus pending requests. A per-lesson view shows how many students completed and mastered each lesson. Recorded results only, using the same rules as the student's T17 page. |
| **حدود الصعوبة** (difficulty bounds) | Minimum and maximum level, integers from 1 to 3 with minimum ≤ maximum: the same `DifficultyBounds` rule and default (1–2) as T13 (PR #22). |
| **الواجبات** (assignments) | Assign a catalog lesson or the final mission, with an optional due date. No duplicates. |
| **سجل القرارات** (audit history) | Every request, decision (who, when, note), bounds change (before and after) and assignment, newest first, for this classroom only. |

The demo page has a «جرّب بصفة» switcher with two made-up teachers and a student, to show that each teacher sees only her or his own classrooms and a student sees nothing. All data on the demo page is labelled sample data.

## Rules (`teacher-controls.js`)

Every function that reads or changes classroom data takes the **actor** first and checks it.

| Rule | Error code |
|---|---|
| Only a teacher of the classroom can read or act on it | `not-a-teacher`, `not-your-classroom` |
| Bounds are integers from 1 to 3 and ordered | `bounds-out-of-range`, `bounds-not-ordered` |
| A request must be for a student of that classroom, a valid level, and a higher level | `student-not-in-classroom`, `level-out-of-range`, `not-a-major-transition` |
| A pending request for the same student and skill is not duplicated | (returns the existing state) |
| Approving above the classroom maximum is refused | `beyond-bounds` |
| A decision is final. Retrying the **same** decision ID is a no-op (a safe network retry), and a different second decision is refused. | `already-decided` |
| Every decision needs a decision ID, and notes are trimmed to 200 characters | `missing-decision-id` |
| Assignments: catalog lessons only, `YYYY-MM-DD` dates, no duplicates | `unknown-activity`, `invalid-date`, `already-assigned` |
| Students may see their own assignments and request statuses, **never teacher notes** | `studentView()` |

**In the app, these rules must run on the server.** The browser cannot be trusted to enforce access. This module is the reference implementation, and its tests are the acceptance checks for the FastAPI version.

## Proposed API (for T01/T03 and T13)

All endpoints use the T01 session. The teacher and the classroom membership come from the session, never from the request body.

| Method and path | Purpose |
|---|---|
| `GET /v1/schools/{school}/teacher/classrooms` | The teacher's classrooms only |
| `GET /v1/schools/{school}/teacher/classrooms/{id}/summary` | Classroom summary (as `classroomSummary()`) |
| `GET /v1/schools/{school}/teacher/classrooms/{id}/bounds` and `PUT` the same path, body `{ minimum, maximum }` | Read or set bounds. A PUT writes an audit event. |
| `GET /v1/schools/{school}/teacher/classrooms/{id}/approvals?status=pending` | Pending requests with `beyond_bounds` |
| `POST /v1/schools/{school}/teacher/approvals/{approvalId}/decision`, body `{ decision, note, decision_id }` | Approve or reject. `decision_id` makes retries safe. |
| `POST /v1/schools/{school}/teacher/classrooms/{id}/assignments`, body `{ activity_id, due_date }` | Assign a lesson |
| `GET /v1/schools/{school}/teacher/classrooms/{id}/audit` | Audit history |

**Exchange with T13:** T13 currently reads bounds from `LUBNA_ADAPTIVE_CLASSROOM_BOUNDS`, and its docs say the T16 write UI and approval service are pending. `boundsForT13()` returns exactly that shape, `{ [classroomId]: { minimum, maximum } }`, so T13 can switch to reading stored bounds. When T13 recommends a harder level outside the current level (`approval_required_for_major_unlock: true`), it creates a request (`requestApproval()`), and only an approved request may unlock it.

**Exchange with T17:** `studentView(studentId)` gives a student's assignments and the status of their own requests, without teacher notes, for the T17 progress page.

## Files

| File | What it is |
|---|---|
| `teacher-controls.js` | The rules: scope, bounds, approvals, decisions, assignments, summary, audit, exports for T13 and T17. No DOM. |
| `progress-core.js`, `catalog.v1.js` | **Copies** of the T17 logic and catalog (PR #26), so teacher and student views count the same way. Merge into one shared module when both are merged. |
| `demo-data.js` | Made-up teachers, classrooms and students for the demo page only. |
| `teacher-dashboard-ui.js` | Prototype browser UI: `mountTeacherDashboard(root, { catalog, loadState, saveState, demo })`. |
| `teacher-dashboard.css` | Styles scoped under `.teacher-dashboard`. The table stacks on phones. |
| `index.html` | Standalone demo page. |
| `teacher-controls.test.js` | Unit tests (Node's built-in runner, no dependencies). |

## Run it

```bash
cd apps/web/src/features/teacher-dashboard
python3 -m http.server 8000   # then open http://localhost:8000
node --test                   # unit tests (Node 18+)
```

## Privacy

Teachers see results for their own classrooms only. Teacher notes are not shown to students. The demo uses made-up names. No camera data is used or shown.

## Accessibility

RTL Arabic with `lang="ar"`. Classroom tabs, approval buttons and form controls are native elements with labels. Feedback uses `aria-live` and words, not colour alone. Approve is disabled, with a written reason, when a request is above the bounds. Touch targets are 44px. Form controls stay readable in a dark host. Checked at 380px and 1000px widths.
