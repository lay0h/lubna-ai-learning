// Run: cd apps/web/src/features/progress-mission && node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  achievements, addRecord, buildCheckResult, estimateLevel, firstTryVsNow, gradeCheck, isValidResult, prePost, recordsFrom,
  scoreGrowth, summarize, unlockedAccessories,
} from './progress.js';
import {
  buildMissionResult, buildPoster, emptyMissionProgress, expected, gradeMissionItem, missionItems, missionReply, missionStatus,
  parseMissionProgress, recordMissionAttempt, resumeStep,
} from './mission.js';
import { catalog } from './catalog.v1.js';
import { mission } from './mission.v1.js';
import { checks } from './checks.v1.js';

const GOOD_PROMPT = 'اكتب 3 معلومات قصيرة عن الأخطبوط لطلاب الصف الرابع';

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

test('T13 estimates: shown as words (never a raw percentage), only with an independent observation', () => {
  const s = summarize(catalog, [], {
    'DA-01': { mastery_probability: 0.82, independent_observations: 3 },
    'VI-02': { mastery_probability: 0.2, independent_observations: 0 }, // cold start: not shown
    'not-in-catalog': { mastery_probability: 0.9, independent_observations: 5 },
  });
  const [da] = lessonOf(s, 'discover-ai.ai-around-me').skills;
  assert.equal(da.level.text, 'في الطريق');
  assert.deepEqual(lessonOf(s, 'visual-intelligence.g4.l01-how-ai-sees').skills, []);
  assert.equal(lessonOf(s, 'discover-ai.ai-around-me').status, 'not-started'); // an estimate is not a recorded result
  assert.equal(estimateLevel(0.97).id, 'secure');
  assert.equal(estimateLevel(0.3).id, 'practice');
});

test('mastery uses T13 when it has evidence for the lesson, otherwise the activity rubric', () => {
  const recs = recordsFrom([result('discover-ai.ai-around-me', { mastery: true }), result('discover-ai.human-vs-ai', { mastery: true })]);
  const s = summarize(catalog, recs, { 'DA-01': { mastery_probability: 0.7, independent_observations: 2 } });
  const t13 = lessonOf(s, 'discover-ai.ai-around-me');
  assert.deepEqual([t13.mastered, t13.masterySource], [false, 't13']); // T13 says not yet, even though the activity said yes
  const act = lessonOf(s, 'discover-ai.human-vs-ai');
  assert.deepEqual([act.mastered, act.masterySource], [true, 'activity']);
  const s2 = summarize(catalog, recs, { 'DA-01': { mastery_probability: 0.96, independent_observations: 5 } });
  assert.equal(lessonOf(s2, 'discover-ai.ai-around-me').mastered, true);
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
  assert.deepEqual(unlockedAccessories(achievements(catalog, s)), ['star']);
  const all2 = summarize(catalog, recordsFrom(catalog.worlds.flatMap((w) => w.lessons.map((l) => result(l.activityId)))));
  assert.deepEqual(unlockedAccessories(achievements(catalog, all2)).sort(), ['antenna', 'bowtie', 'flower', 'glasses', 'headband', 'star']);
  const avatarAccessories = ['glasses', 'crown', 'antenna', 'bowtie', 'star', 'flower', 'heart', 'leaf', 'headband', 'moon'];
  assert.ok(catalog.achievements.every((a) => avatarAccessories.includes(a.accessory)), 'only accessories the avatar supports');
});

// ---------- Pre/post checks ----------

test('checks: every world has two parallel 3-question forms with valid answers and no repeated question', () => {
  for (const w of catalog.worlds) {
    const forms = checks.worlds[w.id];
    assert.ok(forms, w.id);
    assert.equal(forms.pre.length, 3);
    assert.equal(forms.post.length, 3);
    for (const q of [...forms.pre, ...forms.post]) assert.ok(q.options.some((o) => o.id === q.correct), q.id);
    const prompts = new Set(forms.pre.map((q) => q.prompt));
    assert.ok(forms.post.every((q) => !prompts.has(q.prompt) || q.options.map((o) => o.text).join() !== forms.pre.find((p) => p.prompt === q.prompt).options.map((o) => o.text).join()), `${w.id} forms must differ`);
  }
});

test('checks: grading needs every answer, and before/after comes from recorded checks only', () => {
  const qs = checks.worlds.visual_intelligence.pre;
  assert.equal(gradeCheck(qs, { [qs[0].id]: qs[0].correct }).complete, false);
  const pre = buildCheckResult(checks, 'visual_intelligence', 'pre', { [qs[0].id]: qs[0].correct, [qs[1].id]: 'black', [qs[2].id]: '8' }, { eventId: 'c1', now: new Date('2026-12-01T08:00:00Z') });
  assert.equal(isValidResult(pre), true);
  assert.deepEqual([pre.outcome.score, pre.outcome.maxScore], [1, 3]);

  // Before starting the world: only the pre check is offered.
  let recs = recordsFrom([]);
  let pp = prePost(checks, summarize(catalog, recs), recs).visual_intelligence;
  assert.deepEqual([pp.canTakePre, pp.canTakePost, pp.pre, pp.post], [true, false, null, null]);
  // After the pre check and a completed lesson: the post check is offered, the pre check is not.
  recs = recordsFrom([pre, result('visual-intelligence.g4.l01-how-ai-sees')]);
  pp = prePost(checks, summarize(catalog, recs), recs).visual_intelligence;
  assert.deepEqual([pp.canTakePre, pp.canTakePost, pp.pre], [false, true, { score: 1, max: 3 }]);
  const postQs = checks.worlds.visual_intelligence.post;
  const post = buildCheckResult(checks, 'visual_intelligence', 'post', Object.fromEntries(postQs.map((q) => [q.id, q.correct])));
  recs = recordsFrom([pre, result('visual-intelligence.g4.l01-how-ai-sees'), post]);
  pp = prePost(checks, summarize(catalog, recs), recs).visual_intelligence;
  assert.deepEqual([pp.pre, pp.post, pp.canTakePost], [{ score: 1, max: 3 }, { score: 3, max: 3 }, false]);
  // A world started without a pre check never offers it later (no "before" after the fact).
  recs = recordsFrom([result('discover-ai.ai-around-me')]);
  assert.equal(prePost(checks, summarize(catalog, recs), recs).discover_ai.canTakePre, false);
  // Check results count as records but not as lessons.
  assert.equal(summarize(catalog, recordsFrom([pre])).completed, 0);
  assert.equal(summarize(catalog, recordsFrom([pre])).hasAnyRecord, true);
});

// ---------- Final mission ----------

const answerAll = (progress, right = true) => {
  for (const i of missionItems(mission)) {
    const step = mission.steps.find((s) => s.id === i.stepId);
    let answer;
    if (i.type === 'write') answer = GOOD_PROMPT; // the prompt step must be solved to move on
    else {
      const want = expected(step, i);
      const opts = i.type === 'verdict' ? step.verdicts : i.type === 'evidence' ? [...step.cards, step.noCard] : i.options;
      answer = right ? want : opts.find((o) => o.id !== want).id;
    }
    progress.items[i.id] = recordMissionAttempt(progress.items[i.id], gradeMissionItem(mission, i.id, answer));
  }
  return progress;
};

test('mission: one step per world, every item has a T13-style skill and a valid answer', () => {
  assert.deepEqual(mission.steps.map((s) => s.world).sort(), catalog.worlds.map((w) => w.id).sort());
  for (const i of missionItems(mission)) {
    assert.ok(i.skillId, i.id);
    if (i.type === 'write') continue;
    const step = mission.steps.find((s) => s.id === i.stepId);
    const opts = i.type === 'verdict' ? step.verdicts : i.type === 'evidence' ? [...step.cards, step.noCard] : i.options;
    assert.ok(opts.some((o) => o.id === expected(step, i)), i.id);
  }
  assert.ok(mission.masteryThreshold <= missionItems(mission).length);
  const check = mission.steps.find((s) => s.id === 'check');
  assert.deepEqual(check.claims.map((c) => c.verdict).sort(), ['incorrect', 'supported', 'unsupported']);
  // A related decoy card decides nothing.
  assert.ok(check.cards.some((card) => !check.claims.some((c) => c.evidenceId === card.id)));
});

test('mission prompt step: the student writes the prompt, and a clear prompt produces the reply they then check', () => {
  const r1 = missionReply(mission, 'اكتب عن الأخطبوط');
  assert.equal(r1.overflow, true); // no length: long reply
  const r2 = missionReply(mission, 'اكتب 3 معلومات عن الأخطبوط للعلماء');
  assert.equal(r2.simple, false); // wrong audience: hard words
  const r3 = missionReply(mission, GOOD_PROMPT);
  assert.deepEqual(r3.lines, mission.steps.find((s) => s.id === 'check').claims.map((c) => c.text));
  assert.equal(missionReply(mission, 'اكتب عن الأخطبوط، رقم جوالي 0551234567'), null);
  // Grading: unsafe text is not recorded; revisions keep a score history; the text is not kept.
  assert.equal(gradeMissionItem(mission, 'ask:prompt', 'رقم جوالي 0551234567').reason, 'blocked');
  assert.deepEqual(recordMissionAttempt({}, gradeMissionItem(mission, 'ask:prompt', 'رقم جوالي 0551234567')), {});
  let st = recordMissionAttempt(undefined, gradeMissionItem(mission, 'ask:prompt', 'اكتب عن الأخطبوط'));
  st = recordMissionAttempt(st, gradeMissionItem(mission, 'ask:prompt', GOOD_PROMPT));
  assert.deepEqual(st.history, [2, 4]);
  assert.equal(st.correct, true);
  assert.ok(!JSON.stringify(st).includes('اخطبوط') && !JSON.stringify(st).includes('أخطبوط'));
});

test('mission: grading, retries and bad answers', () => {
  assert.equal(gradeMissionItem(mission, 'check:smart:verdict', 'unsupported').correct, true);
  assert.equal(gradeMissionItem(mission, 'check:smart:evidence', 'none').correct, true);
  assert.equal(gradeMissionItem(mission, 'check:arms:evidence', 'dolphins').correct, false); // decoy
  assert.equal(gradeMissionItem(mission, 'check:arms:evidence', 'octopus').correct, true);
  assert.equal(gradeMissionItem(mission, 'check:smart:verdict', 'nope').reason, 'unknown-option');
  assert.equal(gradeMissionItem(mission, 'picture:colour', null).reason, 'no-answer');
  let s = recordMissionAttempt(undefined, gradeMissionItem(mission, 'picture:colour', 'green'));
  s = recordMissionAttempt(s, gradeMissionItem(mission, 'picture:colour', 'purple'));
  assert.deepEqual(s, { attempts: 2, correct: true, lastAnswer: 'purple' });
});

test('mission resume: progress survives a reload and restarts at the first unsolved step', () => {
  const p = emptyMissionProgress(mission);
  assert.equal(resumeStep(mission, p), 0);
  p.items['ask:prompt'] = recordMissionAttempt(undefined, gradeMissionItem(mission, 'ask:prompt', GOOD_PROMPT));
  p.items['check:hearts:verdict'] = recordMissionAttempt(undefined, gradeMissionItem(mission, 'check:hearts:verdict', 'supported'));
  p.drafts['ask:prompt'] = GOOD_PROMPT;
  const back = parseMissionProgress(JSON.stringify(p), mission);
  assert.deepEqual(back.items, p.items);
  assert.deepEqual(back.drafts, p.drafts);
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
