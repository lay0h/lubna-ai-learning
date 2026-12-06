// Run: cd apps/web/src/features/progress-mission && node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { achievements, addRecord, firstTryVsNow, isValidResult, recordsFrom, scoreGrowth, summarize } from './progress.js';
import {
  buildMissionResult, buildPoster, emptyMissionProgress, gradeMissionItem, missionItems, missionStatus, parseMissionProgress,
  recordMissionAttempt, resumeStep,
} from './mission.js';
import { catalog } from './catalog.v1.js';
import { mission } from './mission.v1.js';

let n = 0;
/** A result in the shared shape. items: [[correct, attempts], ...] */
function result(activityId, { completed = true, mastery = true, score, max, at = '2026-12-06T10:00:00Z', items, id } = {}) {
  const its = (items ?? []).map(([correct, attempts], i) => ({ itemId: `i${i}`, correct, attempts }));
  const maxScore = max ?? (its.length || 4);
  return {
    eventId: id ?? `e${++n}`, activityId, contentVersion: '1.0.0', rubricVersion: 'r1', objectiveIds: [], attempts: 1, hintsUsed: 0,
    completed, recordedAt: at,
    outcome: { score: score ?? its.filter((i) => i.correct).length ?? maxScore, maxScore, meetsMastery: mastery, items: its },
  };
}
const lessonOf = (s, id) => s.worlds.flatMap((w) => w.lessons).find((l) => l.activityId === id);

// ---------- Records ----------

test('records: invalid results are ignored', () => {
  const bad = [null, {}, { ...result('discover-ai.ai-around-me'), eventId: '' }, { ...result('x'), recordedAt: 'not a date' },
    { ...result('x'), outcome: { score: 5, maxScore: 4, meetsMastery: true } }, { ...result('x'), completed: 'yes' }];
  for (const b of bad) assert.equal(isValidResult(b), false);
  assert.deepEqual(recordsFrom(bad), []);
});

test('records: replayed event IDs are ignored and the latest result per activity wins', () => {
  const a1 = result('discover-ai.ai-around-me', { at: '2026-12-06T10:00:00Z', completed: false, mastery: false, id: 'a1' });
  const a2 = result('discover-ai.ai-around-me', { at: '2026-12-06T11:00:00Z', id: 'a2' });
  const old = result('discover-ai.ai-around-me', { at: '2026-12-06T09:00:00Z', id: 'a0' });
  let r = recordsFrom([a1, a2, old, a2]);
  assert.equal(r.length, 1);
  assert.equal(r[0].eventId, 'a2'); // an older result arriving late does not overwrite the newer one
  r = addRecord(r, { ...a2, completed: false }); // same event ID, different payload: ignored
  assert.equal(r[0].completed, true);
});

// ---------- Summaries ----------

test('sparse history: no records shows every lesson as not started, with no invented numbers', () => {
  const s = summarize(catalog, []);
  assert.equal(s.hasAnyRecord, false);
  assert.equal(s.completed, 0);
  assert.equal(s.mastered, 0);
  assert.equal(s.total, catalog.worlds.reduce((t, w) => t + w.lessons.length, 0));
  for (const l of s.worlds.flatMap((w) => w.lessons)) {
    assert.equal(l.status, 'not-started');
    assert.equal(l.score, undefined);
    assert.equal(l.compare, null);
  }
  assert.ok(achievements(catalog, s).every((a) => !a.earned));
});

test('completion and mastery are separate', () => {
  const s = summarize(catalog, recordsFrom([
    result('discover-ai.ai-around-me', { completed: true, mastery: false, score: 4, max: 8 }),
    result('discover-ai.human-vs-ai', { completed: false, mastery: false, score: 2, max: 6 }),
    result('discover-ai.responsible-ai', { completed: true, mastery: true, score: 4, max: 4 }),
  ]));
  const w = s.worlds.find((x) => x.id === 'discover_ai');
  assert.deepEqual([w.started, w.completed, w.mastered, w.total], [3, 2, 1, 3]);
  assert.equal(lessonOf(s, 'discover-ai.ai-around-me').status, 'completed');
  assert.equal(lessonOf(s, 'discover-ai.ai-around-me').mastered, false);
  assert.equal(lessonOf(s, 'discover-ai.human-vs-ai').status, 'in-progress');
  assert.deepEqual([s.completed, s.mastered], [2, 1]);
});

test('scope: results for activities outside the catalog are not shown or counted', () => {
  const s = summarize(catalog, recordsFrom([result('someone-else.unknown'), result('discover-ai.ai-around-me')]));
  assert.equal(s.completed, 1);
  assert.ok(!s.worlds.flatMap((w) => w.lessons).some((l) => l.activityId === 'someone-else.unknown'));
});

test('first try vs now uses only attempted items; prompt score growth comes from score history', () => {
  const r = result('ai-detective.space', { items: [[true, 1], [true, 3], [false, 2], [true, 1], [false, 0]] });
  assert.deepEqual(firstTryVsNow(r), { firstTry: 2, now: 3, total: 4 });
  assert.equal(firstTryVsNow(result('x', { items: [] })), null);
  const p = result('prompt-lab.prompt-coach');
  p.outcome.items = [{ itemId: 'bedtime-write', correct: true, attempts: 3, scoreHistory: [1, 2, 4] }];
  assert.deepEqual(scoreGrowth(p), [{ itemId: 'bedtime-write', first: 1, last: 4, revisions: 3 }]);
});

test('T13 estimates are shown only when they rest on an independent observation', () => {
  const s = summarize(catalog, [], {
    'DA-01': { mastery_probability: 0.82, independent_observations: 3 },
    'VI-02': { mastery_probability: 0.2, independent_observations: 0 }, // cold start: not shown
    'not-in-catalog': { mastery_probability: 0.9, independent_observations: 5 },
  });
  assert.deepEqual(lessonOf(s, 'discover-ai.ai-around-me').skills, [{ id: 'DA-01', probability: 0.82, observations: 3 }]);
  assert.deepEqual(lessonOf(s, 'visual-intelligence.g4.l01-how-ai-sees').skills, []);
  assert.equal(lessonOf(s, 'discover-ai.ai-around-me').status, 'not-started'); // an estimate is not a recorded result
});

test('achievements follow their rules from recorded results only', () => {
  const all = catalog.worlds.flatMap((w) => w.lessons.map((l) => result(l.activityId)));
  let s = summarize(catalog, recordsFrom(all));
  let got = Object.fromEntries(achievements(catalog, s).map((a) => [a.id, a.earned]));
  assert.deepEqual(got, { 'first-step': true, explorer: true, 'world-discover_ai': true, 'world-visual_intelligence': true,
    'world-ai_detective': true, 'world-prompt_lab': true, mission: false });
  // Completed but not mastered vision lesson: no Pixel Vision badge.
  s = summarize(catalog, recordsFrom([result('visual-intelligence.g4.l01-how-ai-sees', { mastery: false })]));
  got = Object.fromEntries(achievements(catalog, s).map((a) => [a.id, a.earned]));
  assert.equal(got['world-visual_intelligence'], false);
  assert.equal(got['first-step'], true);
  assert.equal(got.explorer, false);
});

// ---------- Final mission ----------

const answerAll = (progress, right = true) => {
  for (const i of missionItems(mission)) {
    const step = mission.steps.find((s) => s.id === i.stepId);
    const wrong = (i.options ?? step.verdicts).find((o) => o.id !== i.correct).id;
    progress.items[i.id] = recordMissionAttempt(progress.items[i.id], gradeMissionItem(mission, i.id, right ? i.correct : wrong));
  }
  return progress;
};

test('mission: one step per world, every item has a T13-style skill and a valid answer', () => {
  assert.deepEqual(mission.steps.map((s) => s.world).sort(), catalog.worlds.map((w) => w.id).sort());
  for (const i of missionItems(mission)) {
    const step = mission.steps.find((s) => s.id === i.stepId);
    assert.ok(i.skillId, i.id);
    assert.ok((i.options ?? step.verdicts).some((o) => o.id === i.correct), i.id);
  }
  assert.ok(mission.masteryThreshold <= missionItems(mission).length);
  // The detective step has one claim of each verdict.
  assert.deepEqual(mission.steps.find((s) => s.id === 'check').items.map((i) => i.correct).sort(), ['incorrect', 'supported', 'unsupported']);
});

test('mission: grading, retries and bad answers', () => {
  assert.equal(gradeMissionItem(mission, 'ask:prompt', 'clear').correct, true);
  assert.equal(gradeMissionItem(mission, 'ask:prompt', 'vague').correct, false);
  assert.equal(gradeMissionItem(mission, 'check:smart', 'unsupported').correct, true);
  assert.equal(gradeMissionItem(mission, 'check:smart', 'nope').reason, 'unknown-option');
  assert.equal(gradeMissionItem(mission, 'ask:prompt', null).reason, 'no-answer');
  assert.deepEqual(recordMissionAttempt({}, { correct: false, reason: 'no-answer' }), {});
  let s = recordMissionAttempt(undefined, gradeMissionItem(mission, 'ask:prompt', 'vague'));
  s = recordMissionAttempt(s, gradeMissionItem(mission, 'ask:prompt', 'clear'));
  assert.deepEqual(s, { attempts: 2, correct: true, lastAnswer: 'clear' });
});

test('mission resume: progress survives a reload and restarts at the first unsolved step', () => {
  const p = emptyMissionProgress(mission);
  assert.equal(resumeStep(mission, p), 0);
  p.items['ask:prompt'] = recordMissionAttempt(undefined, gradeMissionItem(mission, 'ask:prompt', 'clear'));
  p.items['check:hearts'] = recordMissionAttempt(undefined, gradeMissionItem(mission, 'check:hearts', 'supported'));
  const back = parseMissionProgress(JSON.stringify(p), mission);
  assert.deepEqual(back.items, p.items);
  assert.equal(resumeStep(mission, back), 1); // the check step is only partly solved
  assert.equal(buildPoster(mission, back), null);
  for (const raw of [null, '', '{', JSON.stringify({ v: 9 }), JSON.stringify({ ...p, contentVersion: '0.0.0' })]) {
    assert.deepEqual(parseMissionProgress(raw, mission).items, {});
  }
});

test('mission completes with the camera off: nothing in the mission depends on engagement signals', () => {
  // The mission has no camera input at all; completing every item is enough.
  const p = answerAll(emptyMissionProgress(mission));
  const st = missionStatus(mission, p);
  assert.equal(st.completed, true);
  assert.equal(st.meetsMastery, true);
  assert.equal(resumeStep(mission, p), null);
  assert.ok(!JSON.stringify(mission).toLowerCase().includes('camera'));
});

test('mission: the poster uses the chosen colour and only the supported fact; the result feeds the progress page', () => {
  const p = answerAll(emptyMissionProgress(mission));
  const poster = buildPoster(mission, p);
  assert.deepEqual(poster.colour, [140, 60, 200]);
  assert.deepEqual(poster.facts, ['للأخطبوط ثلاثة قلوب.']);
  assert.deepEqual(poster.removed.map((r) => r.verdict).sort(), ['incorrect', 'unsupported']);
  const r = buildMissionResult(mission, p, { eventId: 'm1', now: new Date('2026-12-06T12:00:00Z') });
  assert.equal(isValidResult(r), true);
  assert.equal(r.activityId, catalog.missionActivityId);
  assert.ok(r.outcome.items.every((i) => i.skillId && i.world));
  const s = summarize(catalog, recordsFrom([r]));
  assert.equal(s.hasAnyRecord, true);
  assert.equal(achievements(catalog, s).find((a) => a.id === 'mission').earned, true);
  // Completed but with wrong answers: completed, not mastered.
  const wrong = buildMissionResult(mission, answerAll(emptyMissionProgress(mission), false));
  assert.equal(wrong.completed, true);
  assert.equal(wrong.outcome.meetsMastery, false);
});
