// Run: cd apps/web/src/features/teacher-dashboard && node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  AccessError, DEFAULT_BOUNDS, ValidationError, assignLesson, assignmentsFor, auditHistory, boundsFor, boundsForT13,
  classroomSummary, decide, pendingApprovals, requestApproval, setBounds, studentView, validateBounds, visibleClassrooms,
} from './teacher-controls.js';
import { catalog } from './catalog.v1.js';

const T = new Date('2026-12-06T09:00:00Z');
const later = (min) => new Date(T.getTime() + min * 60000);
const sara = { userId: 't-sara', role: 'teacher' };
const khalid = { userId: 't-khalid', role: 'teacher' };
const student = { userId: 's1', role: 'student' };

const result = (activityId, { completed = true, mastery = true, id } = {}) => ({
  eventId: id ?? `${activityId}-e`, activityId, contentVersion: '1', rubricVersion: 'r', objectiveIds: [], attempts: 1, hintsUsed: 0,
  completed, recordedAt: '2026-12-05T10:00:00Z', outcome: { score: mastery ? 4 : 2, maxScore: 4, meetsMastery: mastery, items: [] },
});

function base() {
  return {
    classrooms: [
      { id: 'c-4a', name: '4أ', teacherIds: ['t-sara'], studentIds: ['s1', 's2'] },
      { id: 'c-4b', name: '4ب', teacherIds: ['t-khalid'], studentIds: ['s3'] },
    ],
    students: { s1: { name: 'ليان' }, s2: { name: 'سلمان' }, s3: { name: 'هند' } },
    records: {
      s1: [result('discover-ai.ai-around-me'), result('discover-ai.human-vs-ai', { mastery: false })],
      s2: [],
      s3: [result('discover-ai.ai-around-me'), result('ai-detective.space')],
    },
    estimates: {},
    bounds: {},
    approvals: [],
    assignments: [],
    audit: [],
  };
}
const expectCode = (fn, Err, code) => assert.throws(fn, (e) => e instanceof Err && e.code === code);

// ---------- Access isolation ----------

test('access isolation: a teacher sees and acts only on her own classrooms; students see nothing', () => {
  const s = base();
  assert.deepEqual(visibleClassrooms(sara, s), [{ id: 'c-4a', name: '4أ' }]);
  assert.deepEqual(visibleClassrooms(student, s), []);
  assert.deepEqual(visibleClassrooms(null, s), []);
  for (const fn of [
    () => classroomSummary(sara, s, 'c-4b', catalog),
    () => setBounds(sara, s, 'c-4b', { minimum: 1, maximum: 3 }),
    () => pendingApprovals(sara, s, 'c-4b'),
    () => assignLesson(sara, s, 'c-4b', { activityId: 'discover-ai.ai-around-me' }, catalog),
    () => auditHistory(sara, s, 'c-4b'),
    () => assignmentsFor(sara, s, 'c-4b'),
  ]) expectCode(fn, AccessError, 'not-your-classroom');
  expectCode(() => classroomSummary(student, s, 'c-4a', catalog), AccessError, 'not-a-teacher');
  expectCode(() => classroomSummary(sara, s, 'c-nope', catalog), AccessError, 'not-your-classroom');
  // Deciding on another classroom's request is refused too.
  const r = requestApproval(s, { classroomId: 'c-4b', studentId: 's3', skillId: 'DA-01', fromLevel: 1, toLevel: 2 }, { now: T, id: 'ap-k' });
  expectCode(() => decide(sara, r, 'ap-k', { decision: 'approved', decisionId: 'd1' }), AccessError, 'not-your-classroom');
});

test('access isolation: summaries count only the classroom\'s own students', () => {
  const sum = classroomSummary(sara, base(), 'c-4a', catalog);
  assert.deepEqual(sum.students.map((x) => x.id), ['s1', 's2']);
  assert.equal(sum.studentCount, 2);
  const space = sum.byLesson.find((l) => l.id === 'ai-detective.space');
  assert.equal(space.completed, 0); // s3 (another classroom) completed it, but is not counted
  const s1 = sum.students[0];
  assert.deepEqual([s1.completed, s1.mastered], [2, 1]);
  assert.deepEqual(s1.needsHelp, ['الإنسان والذكاء الاصطناعي']);
  const s2 = sum.students[1];
  assert.deepEqual([s2.started, s2.completed, s2.needsHelp], [0, 0, []]); // sparse: no records, nothing invented
});

// ---------- Bounds ----------

test('invalid limits are rejected; valid limits are saved and audited', () => {
  for (const bad of [{}, { minimum: 0, maximum: 2 }, { minimum: 1, maximum: 4 }, { minimum: '1', maximum: 2 }, { minimum: 1.5, maximum: 2 }, { minimum: null, maximum: 2 }]) {
    expectCode(() => validateBounds(bad), ValidationError, 'bounds-out-of-range');
  }
  expectCode(() => validateBounds({ minimum: 3, maximum: 1 }), ValidationError, 'bounds-not-ordered');
  let s = base();
  assert.deepEqual(boundsFor(s, 'c-4a'), DEFAULT_BOUNDS);
  s = setBounds(sara, s, 'c-4a', { minimum: 1, maximum: 3 }, { now: T });
  assert.deepEqual(boundsFor(s, 'c-4a'), { minimum: 1, maximum: 3 });
  const [e] = auditHistory(sara, s, 'c-4a');
  assert.deepEqual([e.type, e.by, e.details.before, e.details.after], ['bounds-set', 't-sara', { minimum: 1, maximum: 2 }, { minimum: 1, maximum: 3 }]);
  assert.equal(setBounds(sara, s, 'c-4a', { minimum: 1, maximum: 3 }), s); // no change, no audit entry
  assert.deepEqual(boundsForT13(s), { 'c-4a': { minimum: 1, maximum: 3 }, 'c-4b': { minimum: 1, maximum: 2 } });
});

// ---------- Approvals ----------

test('pending approval: requests are validated, not duplicated, and flagged when beyond the maximum', () => {
  let s = base();
  expectCode(() => requestApproval(s, { classroomId: 'c-4a', studentId: 's3', skillId: 'DA-01', fromLevel: 1, toLevel: 2 }), ValidationError, 'student-not-in-classroom');
  expectCode(() => requestApproval(s, { classroomId: 'c-4a', studentId: 's1', skillId: 'DA-01', fromLevel: 2, toLevel: 2 }), ValidationError, 'not-a-major-transition');
  expectCode(() => requestApproval(s, { classroomId: 'c-4a', studentId: 's1', skillId: 'DA-01', fromLevel: 1, toLevel: 4 }), ValidationError, 'level-out-of-range');
  s = requestApproval(s, { classroomId: 'c-4a', studentId: 's1', skillId: 'DA-01', fromLevel: 1, toLevel: 2, reason: 'high_mastery' }, { now: T, id: 'ap-1' });
  s = requestApproval(s, { classroomId: 'c-4a', studentId: 's1', skillId: 'DA-01', fromLevel: 1, toLevel: 2 }, { now: later(5), id: 'ap-dup' });
  s = requestApproval(s, { classroomId: 'c-4a', studentId: 's2', skillId: 'VI-02', fromLevel: 2, toLevel: 3 }, { now: later(1), id: 'ap-2' });
  const pending = pendingApprovals(sara, s, 'c-4a');
  assert.deepEqual(pending.map((a) => a.id), ['ap-1', 'ap-2']); // duplicate not added; oldest first
  assert.deepEqual(pending.map((a) => a.beyondBounds), [false, true]); // level 3 is beyond the default maximum 2
  assert.equal(classroomSummary(sara, s, 'c-4a', catalog).students[0].pending, 1);
});

test('decisions: beyond-bounds approval is refused until bounds are raised; repeated decisions are safe', () => {
  let s = base();
  s = requestApproval(s, { classroomId: 'c-4a', studentId: 's2', skillId: 'VI-02', fromLevel: 2, toLevel: 3 }, { now: T, id: 'ap-2' });
  expectCode(() => decide(sara, s, 'ap-2', { decision: 'approved', decisionId: 'd1' }), ValidationError, 'beyond-bounds');
  expectCode(() => decide(sara, s, 'ap-2', { decision: 'maybe', decisionId: 'd1' }), ValidationError, 'invalid-decision');
  expectCode(() => decide(sara, s, 'ap-2', { decision: 'approved' }), ValidationError, 'missing-decision-id');
  expectCode(() => decide(sara, s, 'nope', { decision: 'approved', decisionId: 'd1' }), ValidationError, 'unknown-approval');
  s = setBounds(sara, s, 'c-4a', { minimum: 1, maximum: 3 }, { now: later(1) });
  s = decide(sara, s, 'ap-2', { decision: 'approved', decisionId: 'd1', note: '  ممتاز في المختبر  ' }, { now: later(2) });
  const a = s.approvals.find((x) => x.id === 'ap-2');
  assert.deepEqual([a.status, a.decision.by, a.decision.note], ['approved', 't-sara', 'ممتاز في المختبر']);
  // Retrying the same decision (same id) changes nothing and adds no audit entry.
  const auditCount = s.audit.length;
  assert.equal(decide(sara, s, 'ap-2', { decision: 'approved', decisionId: 'd1' }), s);
  assert.equal(s.audit.length, auditCount);
  // A different second decision is refused.
  expectCode(() => decide(sara, s, 'ap-2', { decision: 'rejected', decisionId: 'd2' }), ValidationError, 'already-decided');
  expectCode(() => decide(sara, s, 'ap-2', { decision: 'approved', decisionId: 'd3' }), ValidationError, 'already-decided');
  assert.deepEqual(pendingApprovals(sara, s, 'c-4a'), []);
});

test('audit history is complete, newest first, and per classroom', () => {
  let s = base();
  s = requestApproval(s, { classroomId: 'c-4a', studentId: 's1', skillId: 'DA-01', fromLevel: 1, toLevel: 2 }, { now: T, id: 'ap-1' });
  s = decide(sara, s, 'ap-1', { decision: 'rejected', decisionId: 'd1', note: 'لننتظر أسبوعًا' }, { now: later(3) });
  s = assignLesson(sara, s, 'c-4a', { activityId: 'ai-detective.space', dueDate: '2026-12-10' }, catalog, { now: later(4) });
  s = requestApproval(s, { classroomId: 'c-4b', studentId: 's3', skillId: 'DA-01', fromLevel: 1, toLevel: 2 }, { now: later(5), id: 'ap-k' });
  const h = auditHistory(sara, s, 'c-4a');
  assert.deepEqual(h.map((e) => e.type), ['lesson-assigned', 'approval-rejected', 'approval-requested']);
  assert.equal(h[1].details.note, 'لننتظر أسبوعًا');
  assert.ok(h.every((e) => e.classroomId === 'c-4a'));
  assert.deepEqual(auditHistory(khalid, s, 'c-4b').map((e) => e.type), ['approval-requested']);
});

// ---------- Assignments and T17 ----------

test('assignments: only catalog lessons, valid dates, no duplicates; students see their own, without teacher notes', () => {
  let s = base();
  expectCode(() => assignLesson(sara, s, 'c-4a', { activityId: 'made-up' }, catalog), ValidationError, 'unknown-activity');
  expectCode(() => assignLesson(sara, s, 'c-4a', { activityId: 'ai-detective.space', dueDate: '10/12/2026' }, catalog), ValidationError, 'invalid-date');
  s = assignLesson(sara, s, 'c-4a', { activityId: 'ai-detective.space', dueDate: '2026-12-10' }, catalog, { now: T });
  expectCode(() => assignLesson(sara, s, 'c-4a', { activityId: 'ai-detective.space' }, catalog), ValidationError, 'already-assigned');
  s = assignLesson(sara, s, 'c-4a', { activityId: catalog.missionActivityId }, catalog, { now: T });
  assert.equal(assignmentsFor(sara, s, 'c-4a').length, 2);
  s = requestApproval(s, { classroomId: 'c-4a', studentId: 's1', skillId: 'DA-01', fromLevel: 1, toLevel: 2 }, { now: T, id: 'ap-1' });
  s = decide(sara, s, 'ap-1', { decision: 'rejected', decisionId: 'd', note: 'ملاحظة خاصة للمعلمة' }, { now: T });
  const v = studentView(s, 's1');
  assert.deepEqual(v.assignments, [{ activityId: 'ai-detective.space', dueDate: '2026-12-10' }, { activityId: catalog.missionActivityId, dueDate: null }]);
  assert.deepEqual(v.approvals, [{ skillId: 'DA-01', toLevel: 2, status: 'rejected' }]);
  assert.ok(!JSON.stringify(v).includes('ملاحظة خاصة'));
  assert.deepEqual(studentView(s, 's3').assignments, []); // another classroom's assignments are not shown
});
