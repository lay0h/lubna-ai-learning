// T16 — SAMPLE data for the standalone demo page only: made-up teachers, classrooms and students.
// It is labelled on screen and kept on this device. In the app, data comes from T01/T03 (FastAPI).
import { catalog } from './catalog.v1.js';

const lessons = catalog.worlds.flatMap((w) => w.lessons.map((l) => l.activityId));

/** Results for the first `done` lessons; every `weakEvery`-th one is completed but not mastered. */
function results(studentId, done, weakEvery = 0, day = 1) {
  return lessons.slice(0, done).map((activityId, i) => {
    const weak = weakEvery && (i + 1) % weakEvery === 0;
    return {
      eventId: `demo-${studentId}-${i}`, activityId, contentVersion: '1.0.0', rubricVersion: 'demo', objectiveIds: [],
      attempts: 6, hintsUsed: 0, completed: true, recordedAt: `2026-12-0${Math.min(day + Math.floor(i / 4), 6)}T10:00:00Z`,
      outcome: { score: weak ? 3 : 6, maxScore: 6, meetsMastery: !weak, items: [] },
    };
  });
}

export function demoState() {
  return {
    teachers: [
      { userId: 't-sara', role: 'teacher', name: 'المعلمة سارة' },
      { userId: 't-khalid', role: 'teacher', name: 'المعلم خالد' },
    ],
    studentActor: { userId: 's-layan', role: 'student', name: 'الطالبة ليان' },
    classrooms: [
      { id: 'c-4a', name: 'الصف الرابع (أ)', teacherIds: ['t-sara'], studentIds: ['s-layan', 's-salman', 's-reem', 's-faisal', 's-noura'] },
      { id: 'c-4b', name: 'الصف الرابع (ب)', teacherIds: ['t-sara'], studentIds: ['s-hind', 's-omar', 's-jana'] },
      { id: 'c-4c', name: 'الصف الرابع (ج)', teacherIds: ['t-khalid'], studentIds: ['s-yousef', 's-dana'] },
    ],
    students: {
      's-layan': { name: 'ليان' }, 's-salman': { name: 'سلمان' }, 's-reem': { name: 'ريم' }, 's-faisal': { name: 'فيصل' },
      's-noura': { name: 'نورة' }, 's-hind': { name: 'هند' }, 's-omar': { name: 'عمر' }, 's-jana': { name: 'جنى' },
      's-yousef': { name: 'يوسف' }, 's-dana': { name: 'دانة' },
    },
    records: {
      's-layan': results('s-layan', 12, 5, 1),
      's-salman': results('s-salman', 6, 3, 2),
      's-reem': results('s-reem', 15, 0, 1),
      's-faisal': results('s-faisal', 2, 2, 4),
      's-noura': [],
      's-hind': results('s-hind', 9, 4, 2),
      's-omar': results('s-omar', 4, 0, 3),
      's-jana': results('s-jana', 1, 0, 5),
      's-yousef': results('s-yousef', 7, 3, 2),
      's-dana': results('s-dana', 3, 0, 3),
    },
    estimates: {
      's-reem': { 'DA-01': { mastery_probability: 0.97, independent_observations: 5 } },
      's-layan': { 'DA-01': { mastery_probability: 0.96, independent_observations: 4 } },
    },
    bounds: { 'c-4a': { minimum: 1, maximum: 2 } },
    approvals: [
      { id: 'ap-1', classroomId: 'c-4a', studentId: 's-reem', skillId: 'DA-01', fromLevel: 1, toLevel: 2, reason: { code: 'high_mastery', probability: 0.97, observations: 5 }, status: 'pending', requestedAt: '2026-12-05T11:00:00Z' },
      { id: 'ap-2', classroomId: 'c-4a', studentId: 's-layan', skillId: 'DA-01', fromLevel: 2, toLevel: 3, reason: { code: 'high_mastery', probability: 0.96, observations: 4 }, status: 'pending', requestedAt: '2026-12-05T12:30:00Z' },
      { id: 'ap-3', classroomId: 'c-4a', studentId: 's-salman', skillId: 't13-claim-status', fromLevel: 1, toLevel: 2, reason: { code: 'high_mastery', probability: 0.95, observations: 3 }, status: 'pending', requestedAt: '2026-12-06T08:00:00Z' },
      { id: 'ap-0', classroomId: 'c-4a', studentId: 's-faisal', skillId: 'VI-02', fromLevel: 1, toLevel: 2, reason: { code: 'high_mastery', probability: 0.95, observations: 3 }, status: 'rejected', requestedAt: '2026-12-03T09:00:00Z',
        decision: { id: 'd-0', by: 't-sara', at: '2026-12-03T13:00:00Z', note: 'يحتاج تدريبًا أكثر على الألوان أولًا.' } },
      { id: 'ap-k', classroomId: 'c-4c', studentId: 's-yousef', skillId: 'DA-01', fromLevel: 1, toLevel: 2, reason: { code: 'high_mastery', probability: 0.96, observations: 4 }, status: 'pending', requestedAt: '2026-12-05T10:00:00Z' },
    ],
    assignments: [
      { id: 'as-1', classroomId: 'c-4a', activityId: 'ai-detective.underwater', dueDate: '2026-12-10', by: 't-sara', at: '2026-12-04T09:00:00Z' },
    ],
    audit: [
      { id: 'au-1', classroomId: 'c-4a', type: 'lesson-assigned', by: 't-sara', at: '2026-12-04T09:00:00Z', details: { activityId: 'ai-detective.underwater', dueDate: '2026-12-10' } },
      { id: 'au-2', classroomId: 'c-4a', type: 'approval-requested', by: 'system:t13', at: '2026-12-03T09:00:00Z', details: { approvalId: 'ap-0', studentId: 's-faisal', skillId: 'VI-02', fromLevel: 1, toLevel: 2 } },
      { id: 'au-3', classroomId: 'c-4a', type: 'approval-rejected', by: 't-sara', at: '2026-12-03T13:00:00Z', details: { approvalId: 'ap-0', studentId: 's-faisal', skillId: 'VI-02', toLevel: 2, note: 'يحتاج تدريبًا أكثر على الألوان أولًا.' } },
    ],
  };
}
