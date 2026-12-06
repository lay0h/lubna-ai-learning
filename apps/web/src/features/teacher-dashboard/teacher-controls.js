// T16 — Teacher controls: classroom scope, difficulty bounds, approvals, assignments and audit history (no DOM).
//
// Every function that reads or changes classroom data takes the ACTOR first and checks it. In the app the
// same rules must run on the server (FastAPI, with the T01 session): this module is the reference
// implementation and its tests are the acceptance checks. State is never mutated; functions return a new state.
//
// State shape:
// {
//   classrooms: [{ id, name, teacherIds: [], studentIds: [] }],
//   students: { [studentId]: { name } },
//   records: { [studentId]: [activityResult] },          // shared activity-result shape (T02–T17)
//   estimates: { [studentId]: { [skillId]: { mastery_probability, independent_observations } } },  // T13
//   bounds: { [classroomId]: { minimum, maximum } },      // T13 DifficultyBounds, integers 1..3
//   approvals: [{ id, classroomId, studentId, skillId, fromLevel, toLevel, reason, status, requestedAt,
//                 decision?: { id, by, at, note } }],
//   assignments: [{ id, classroomId, activityId, dueDate, by, at }],
//   audit: [{ id, classroomId, type, by, at, details }],
// }
import { achievements, recordsFrom, summarize } from './progress-core.js';

export const LEVEL_MIN = 1;
export const LEVEL_MAX = 3;
export const DEFAULT_BOUNDS = Object.freeze({ minimum: 1, maximum: 2 }); // same default as T13

export class AccessError extends Error {
  constructor(code) { super(code); this.code = code; }
}
export class ValidationError extends Error {
  constructor(code) { super(code); this.code = code; }
}

// ---------- Scope ----------

/** Throws unless the actor is a teacher of this classroom. */
export function assertTeacherOf(actor, state, classroomId) {
  if (!actor || actor.role !== 'teacher') throw new AccessError('not-a-teacher');
  const room = state.classrooms.find((c) => c.id === classroomId);
  if (!room || !room.teacherIds.includes(actor.userId)) throw new AccessError('not-your-classroom');
  return room;
}

/** Classrooms the actor teaches. Students and unknown actors see none. */
export function visibleClassrooms(actor, state) {
  if (!actor || actor.role !== 'teacher') return [];
  return state.classrooms.filter((c) => c.teacherIds.includes(actor.userId)).map(({ id, name }) => ({ id, name }));
}

// ---------- Bounds ----------

export function validateBounds(input) {
  const { minimum, maximum } = input ?? {};
  const ok = (v) => Number.isInteger(v) && v >= LEVEL_MIN && v <= LEVEL_MAX;
  if (!ok(minimum) || !ok(maximum)) throw new ValidationError('bounds-out-of-range');
  if (minimum > maximum) throw new ValidationError('bounds-not-ordered');
  return { minimum, maximum };
}

export function boundsFor(state, classroomId) {
  return state.bounds?.[classroomId] ?? DEFAULT_BOUNDS;
}

let counter = 0;
const newId = (prefix) => `${prefix}-${Date.now().toString(36)}-${(++counter).toString(36)}`;
const audit = (state, entry) => [...state.audit, { id: newId('audit'), ...entry }];

/** Set a classroom's difficulty bounds. Records who changed what, from what, and when. */
export function setBounds(actor, state, classroomId, input, { now = new Date() } = {}) {
  assertTeacherOf(actor, state, classroomId);
  const next = validateBounds(input);
  const before = boundsFor(state, classroomId);
  if (before.minimum === next.minimum && before.maximum === next.maximum) return state; // nothing changed
  return {
    ...state,
    bounds: { ...state.bounds, [classroomId]: next },
    audit: audit(state, { classroomId, type: 'bounds-set', by: actor.userId, at: now.toISOString(), details: { before, after: next } }),
  };
}

// ---------- Approvals ----------

/**
 * Record a request for a major transition (from T13's recommendation). Not a teacher action.
 * A pending request for the same student and skill is not duplicated.
 */
export function requestApproval(state, { classroomId, studentId, skillId, fromLevel, toLevel, reason }, { now = new Date(), id = newId('approval') } = {}) {
  const room = state.classrooms.find((c) => c.id === classroomId);
  if (!room || !room.studentIds.includes(studentId)) throw new ValidationError('student-not-in-classroom');
  for (const v of [fromLevel, toLevel]) if (!Number.isInteger(v) || v < LEVEL_MIN || v > LEVEL_MAX) throw new ValidationError('level-out-of-range');
  if (toLevel <= fromLevel) throw new ValidationError('not-a-major-transition');
  const pending = state.approvals.find((a) => a.status === 'pending' && a.studentId === studentId && a.skillId === skillId && a.classroomId === classroomId);
  if (pending) return state;
  const approval = { id, classroomId, studentId, skillId, fromLevel, toLevel, reason: reason ?? null, status: 'pending', requestedAt: now.toISOString() };
  return {
    ...state,
    approvals: [...state.approvals, approval],
    audit: audit(state, { classroomId, type: 'approval-requested', by: 'system:t13', at: approval.requestedAt, details: { approvalId: id, studentId, skillId, fromLevel, toLevel } }),
  };
}

/** Pending approvals in one classroom, oldest first, each marked if it is beyond the classroom's maximum. */
export function pendingApprovals(actor, state, classroomId) {
  assertTeacherOf(actor, state, classroomId);
  const { maximum } = boundsFor(state, classroomId);
  return state.approvals
    .filter((a) => a.classroomId === classroomId && a.status === 'pending')
    .sort((a, b) => a.requestedAt.localeCompare(b.requestedAt))
    .map((a) => ({ ...a, beyondBounds: a.toLevel > maximum }));
}

/**
 * Approve or reject a pending request.
 * - Approving beyond the classroom maximum is refused: raise the bounds first (an explicit, audited step).
 * - A decision is final. Replaying the SAME decision id is a no-op (safe retry); a different second decision is refused.
 */
export function decide(actor, state, approvalId, { decision, note = '', decisionId }, { now = new Date() } = {}) {
  const a = state.approvals.find((x) => x.id === approvalId);
  if (!a) throw new ValidationError('unknown-approval');
  assertTeacherOf(actor, state, a.classroomId);
  if (!['approved', 'rejected'].includes(decision)) throw new ValidationError('invalid-decision');
  if (typeof decisionId !== 'string' || !decisionId) throw new ValidationError('missing-decision-id');
  if (a.status !== 'pending') {
    if (a.decision?.id === decisionId && a.status === decision) return state; // retried request
    throw new ValidationError('already-decided');
  }
  if (decision === 'approved' && a.toLevel > boundsFor(state, a.classroomId).maximum) throw new ValidationError('beyond-bounds');
  const cleanNote = String(note).trim().slice(0, 200);
  const updated = { ...a, status: decision, decision: { id: decisionId, by: actor.userId, at: now.toISOString(), note: cleanNote } };
  return {
    ...state,
    approvals: state.approvals.map((x) => (x.id === approvalId ? updated : x)),
    audit: audit(state, { classroomId: a.classroomId, type: `approval-${decision}`, by: actor.userId, at: updated.decision.at, details: { approvalId, studentId: a.studentId, skillId: a.skillId, toLevel: a.toLevel, note: cleanNote } }),
  };
}

// ---------- Assignments ----------

export function assignLesson(actor, state, classroomId, { activityId, dueDate = null }, catalog, { now = new Date(), id = newId('assignment') } = {}) {
  assertTeacherOf(actor, state, classroomId);
  const known = catalog.worlds.some((w) => w.lessons.some((l) => l.activityId === activityId)) || activityId === catalog.missionActivityId;
  if (!known) throw new ValidationError('unknown-activity');
  if (dueDate != null && (!/^\d{4}-\d{2}-\d{2}$/.test(dueDate) || Number.isNaN(Date.parse(dueDate)))) throw new ValidationError('invalid-date');
  if (state.assignments.some((x) => x.classroomId === classroomId && x.activityId === activityId)) throw new ValidationError('already-assigned');
  const assignment = { id, classroomId, activityId, dueDate, by: actor.userId, at: now.toISOString() };
  return {
    ...state,
    assignments: [...state.assignments, assignment],
    audit: audit(state, { classroomId, type: 'lesson-assigned', by: actor.userId, at: assignment.at, details: { activityId, dueDate } }),
  };
}

export function assignmentsFor(actor, state, classroomId) {
  assertTeacherOf(actor, state, classroomId);
  return state.assignments.filter((a) => a.classroomId === classroomId);
}

// ---------- Summaries and history ----------

/**
 * Classroom summary from recorded results only (same rules as the student's T17 page).
 * Each student gets counts and a short, explainable "may need help" list: lessons completed but not mastered.
 */
export function classroomSummary(actor, state, classroomId, catalog) {
  const room = assertTeacherOf(actor, state, classroomId);
  const students = room.studentIds.map((id) => {
    const s = summarize(catalog, recordsFrom(state.records?.[id] ?? []), state.estimates?.[id] ?? {});
    const lessons = s.worlds.flatMap((w) => w.lessons);
    return {
      id,
      name: state.students[id]?.name ?? id,
      started: s.started,
      completed: s.completed,
      mastered: s.mastered,
      total: s.total,
      needsHelp: lessons.filter((l) => l.status === 'completed' && !l.mastered).map((l) => l.title),
      badges: achievements(catalog, s).filter((a) => a.earned).length,
      pending: state.approvals.filter((a) => a.studentId === id && a.classroomId === classroomId && a.status === 'pending').length,
    };
  });
  const lessonIds = catalog.worlds.flatMap((w) => w.lessons.map((l) => ({ id: l.activityId, title: l.title, world: w.title })));
  const byLesson = lessonIds.map((l) => {
    const recs = room.studentIds.map((sid) => recordsFrom(state.records?.[sid] ?? []).find((r) => r.activityId === l.id)).filter(Boolean);
    return { ...l, completed: recs.filter((r) => r.completed).length, mastered: recs.filter((r) => r.outcome.meetsMastery).length, of: room.studentIds.length };
  });
  return { classroom: { id: room.id, name: room.name }, studentCount: room.studentIds.length, students, byLesson };
}

/** Audit history of one classroom, newest first. */
export function auditHistory(actor, state, classroomId) {
  assertTeacherOf(actor, state, classroomId);
  return state.audit.filter((e) => e.classroomId === classroomId).sort((a, b) => b.at.localeCompare(a.at));
}

// ---------- Exchange with T13 and T17 ----------

/** Bounds in the shape T13 reads (`LUBNA_ADAPTIVE_CLASSROOM_BOUNDS`: { [classroomId]: { minimum, maximum } }). */
export function boundsForT13(state) {
  return Object.fromEntries(state.classrooms.map((c) => [c.id, { ...boundsFor(state, c.id) }]));
}

/** What a student may see (for T17): their assignments and the status of their own requests, without teacher notes. */
export function studentView(state, studentId) {
  const rooms = state.classrooms.filter((c) => c.studentIds.includes(studentId)).map((c) => c.id);
  return {
    assignments: state.assignments.filter((a) => rooms.includes(a.classroomId)).map(({ activityId, dueDate }) => ({ activityId, dueDate })),
    approvals: state.approvals.filter((a) => a.studentId === studentId).map(({ skillId, toLevel, status }) => ({ skillId, toLevel, status })),
  };
}
