// Run: cd apps/web/src/features/discover-ai && node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  activityStatus,
  buildActivityResult,
  emptyProgress,
  gradeItem,
  parseProgress,
  recordAttempt,
  resumeIndex,
  serializeProgress,
} from './discover-ai.js';
import { content } from './content.v1.js';

const [aroundMe, humanVsAi, responsible] = content.activities;

/** Answer every item of an activity, correctly or not. */
function answerAll(progress, activity, correct = true) {
  for (const item of activity.items) {
    const wrong = item.options.find((o) => o.id !== item.correctOptionId).id;
    progress.items[item.id] = recordAttempt(progress.items[item.id], gradeItem(item, correct ? item.correctOptionId : wrong));
  }
  return progress;
}

test('content: three activities, well-formed items, unique ids', () => {
  assert.deepEqual(content.activities.map((a) => a.id), ['ai-around-me', 'human-vs-ai', 'responsible-ai']);
  const ids = new Set();
  for (const a of content.activities) {
    assert.ok(a.masteryThreshold > 0 && a.masteryThreshold <= a.items.length, `${a.id} threshold`);
    assert.ok(a.objectiveId && a.rubricVersion && a.activityId);
    for (const item of a.items) {
      assert.ok(!ids.has(item.id), `duplicate ${item.id}`);
      ids.add(item.id);
      assert.ok(item.options.length >= 2, `${item.id} options`);
      assert.ok(item.options.some((o) => o.id === item.correctOptionId), `${item.id} correct option`);
      assert.equal(new Set(item.options.map((o) => o.id)).size, item.options.length, `${item.id} option ids`);
      assert.ok(item.feedback.correct && item.feedback.incorrect, `${item.id} feedback`);
    }
  }
  // AI Around Me is balanced so guessing one answer for everything cannot pass.
  const aiCount = aroundMe.items.filter((i) => i.correctOptionId === 'ai').length;
  assert.equal(aiCount, aroundMe.items.length / 2);
  assert.ok(aiCount < aroundMe.masteryThreshold);
  // The user story asks the student to identify one limitation of AI.
  assert.ok(humanVsAi.items.some((i) => i.id === 'limitation'));
});

test('grading: correct, wrong, missing and unknown answers', () => {
  const item = aroundMe.items[0];
  assert.equal(gradeItem(item, item.correctOptionId).correct, true);
  assert.equal(gradeItem(item, 'not-ai').correct, false);
  assert.equal(gradeItem(item, null).reason, 'no-answer');
  assert.equal(gradeItem(item, 'banana').reason, 'unknown-option');
});

test('retries count attempts and keep a correct answer', () => {
  let s = recordAttempt(undefined, { correct: false, answer: 'x' });
  s = recordAttempt(s, { correct: true, answer: 'y' });
  s = recordAttempt(s, { correct: false, answer: 'z' });
  assert.deepEqual(s, { attempts: 3, correct: true, lastAnswer: 'z' });
});

test('status separates completion from mastery', () => {
  const p = emptyProgress(content);
  assert.deepEqual(activityStatus(responsible, p), { answered: 0, total: 4, correct: 0, completed: false, meetsMastery: false });
  answerAll(p, responsible, false);
  const st = activityStatus(responsible, p);
  assert.equal(st.completed, true);
  assert.equal(st.meetsMastery, false);
  answerAll(p, responsible, true);
  assert.equal(activityStatus(responsible, p).meetsMastery, true);
});

test('resume: progress survives a save/load round trip and points to the next activity', () => {
  const p = answerAll(emptyProgress(content), aroundMe);
  p.items[humanVsAi.items[0].id] = recordAttempt(undefined, { correct: true, answer: 'ai' });
  const restored = parseProgress(serializeProgress(p), content);
  assert.deepEqual(restored.items, p.items);
  assert.equal(resumeIndex(content, restored), 1);
  answerAll(restored, humanVsAi);
  answerAll(restored, responsible);
  assert.equal(resumeIndex(content, restored), null);
});

test('resume: bad or outdated saved data starts fresh instead of crashing', () => {
  for (const raw of [null, '', 'not json', '{}', '[]', JSON.stringify({ v: 99, items: {} })]) {
    assert.deepEqual(parseProgress(raw, content).items, {}, `raw=${raw}`);
  }
  const oldVersion = { ...emptyProgress(content), contentVersion: '0.9.0', items: { 'voice-assistant': { attempts: 1, correct: true } } };
  assert.deepEqual(parseProgress(JSON.stringify(oldVersion), content).items, {});
  const mixed = { ...emptyProgress(content), items: { 'voice-assistant': { attempts: 2, correct: true }, ghost: { attempts: 1 }, 'light-switch': { attempts: -1 } } };
  assert.deepEqual(Object.keys(parseProgress(JSON.stringify(mixed), content).items), ['voice-assistant']);
});

test('activity result follows the proposed contract', () => {
  const p = answerAll(emptyProgress(content), humanVsAi);
  p.items.limitation = recordAttempt(recordAttempt(undefined, { correct: false, answer: 'knows-all' }), { correct: true, answer: 'few-examples' });
  const r = buildActivityResult(content, humanVsAi, p, { now: new Date('2026-12-04T12:00:00Z'), eventId: 'e1' });
  assert.equal(r.eventId, 'e1');
  assert.equal(r.activityId, 'discover-ai.human-vs-ai');
  assert.equal(r.contentVersion, '1.0.0');
  assert.equal(r.rubricVersion, 'da-human-1');
  assert.deepEqual(r.objectiveIds, ['DA-02']);
  assert.equal(r.attempts, humanVsAi.items.length + 1);
  assert.equal(r.completed, true);
  assert.equal(r.outcome.score, 6);
  assert.equal(r.outcome.meetsMastery, true);
  assert.equal(r.outcome.items.find((i) => i.itemId === 'limitation').attempts, 2);
  assert.equal(r.recordedAt, '2026-12-04T12:00:00.000Z');
});
