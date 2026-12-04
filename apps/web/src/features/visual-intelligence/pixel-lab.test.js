// Run: cd apps/web/src/features/visual-intelligence && node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  buildActivityResult,
  channelDistance,
  clampChannel,
  gradeItem,
  gridFromPattern,
  gridSize,
  makeColor,
  matchesTarget,
  setPixel,
  toHex,
} from './pixel-lab.js';
import { lesson } from './lesson.v1.js';

test('RGB boundaries are clamped to 0–255 whole numbers', () => {
  assert.equal(clampChannel(-1), 0);
  assert.equal(clampChannel(0), 0);
  assert.equal(clampChannel(255), 255);
  assert.equal(clampChannel(256), 255);
  assert.equal(clampChannel(12.6), 13);
  assert.equal(clampChannel('200'), 200);
  assert.equal(clampChannel('abc'), 0);
  assert.equal(clampChannel(NaN), 0);
  assert.equal(clampChannel(Infinity), 0);
});

test('hex output matches channel values', () => {
  assert.equal(toHex(makeColor(0, 0, 0)), '#000000');
  assert.equal(toHex(makeColor(255, 255, 255)), '#ffffff');
  assert.equal(toHex(makeColor(255, 204, 0)), '#ffcc00');
});

test('lesson example builds an 8×8 grid', () => {
  const grid = gridFromPattern(lesson.example.pattern, lesson.example.palette);
  assert.deepEqual(gridSize(grid), { rows: 8, cols: 8 });
});

test('bad patterns are rejected', () => {
  assert.throws(() => gridFromPattern(['ab', 'a'], { a: { r: 0, g: 0, b: 0 }, b: { r: 0, g: 0, b: 0 } }));
  assert.throws(() => gridFromPattern(['ax'], { a: { r: 0, g: 0, b: 0 } }));
  assert.throws(() => gridFromPattern([], {}));
});

test('changing one pixel changes only that pixel and keeps the original', () => {
  const grid = gridFromPattern(lesson.example.pattern, lesson.example.palette);
  const before = JSON.stringify(grid);
  const next = setPixel(grid, 2, 3, { r: 300, g: -5, b: 10 });
  assert.equal(JSON.stringify(grid), before);
  assert.deepEqual(next[2][3], { r: 255, g: 0, b: 10 });
  let changed = 0;
  for (let r = 0; r < 8; r++) for (let c = 0; c < 8; c++) {
    if (JSON.stringify(grid[r][c]) !== JSON.stringify(next[r][c])) changed++;
  }
  assert.equal(changed, 1);
  assert.throws(() => setPixel(grid, 8, 0, { r: 0, g: 0, b: 0 }), RangeError);
});

test('target matching uses per-channel tolerance', () => {
  const yellow = { r: 255, g: 255, b: 0 };
  assert.equal(channelDistance({ r: 230, g: 255, b: 20 }, yellow), 25);
  assert.ok(matchesTarget({ r: 230, g: 240, b: 20 }, yellow, 30));
  assert.ok(!matchesTarget({ r: 255, g: 255, b: 60 }, yellow, 30));
  assert.ok(!matchesTarget({ r: 255, g: 0, b: 0 }, yellow, 30));
});

test('rubric grading for mix and choice items', () => {
  const [mix, zero] = lesson.check.items;
  assert.equal(gradeItem(mix, { r: 250, g: 250, b: 5 }).correct, true);
  assert.equal(gradeItem(mix, { r: 255, g: 0, b: 0 }).correct, false);
  assert.equal(gradeItem(mix, null).reason, 'no-answer');
  assert.equal(gradeItem(zero, 'black').correct, true);
  assert.equal(gradeItem(zero, 'white').correct, false);
  assert.equal(gradeItem(zero, null).reason, 'no-answer');
});

test('every lesson item is well-formed', () => {
  const objectiveIds = new Set(lesson.objectives.map((o) => o.id));
  const ids = new Set();
  for (const item of lesson.check.items) {
    assert.ok(!ids.has(item.id), `duplicate id ${item.id}`);
    ids.add(item.id);
    assert.ok(objectiveIds.has(item.objectiveId), `${item.id} has unknown objective`);
    assert.ok(item.hints.length > 0, `${item.id} needs a hint`);
    if (item.type === 'choice') {
      assert.ok(item.options.some((o) => o.id === item.correctOptionId), `${item.id} correct option missing`);
    }
  }
  for (const id of objectiveIds) {
    assert.ok(lesson.check.items.some((i) => i.objectiveId === id), `objective ${id} is never checked`);
  }
});

test('activity result follows the proposed contract and separates completion from mastery', () => {
  const states = {
    'mix-yellow': { attempts: 2, hintsUsed: 1, correct: true, lastAnswer: { r: 255, g: 250, b: 0 } },
    'all-zero': { attempts: 1, hintsUsed: 0, correct: true, lastAnswer: 'black' },
    'count-pixels': { attempts: 1, hintsUsed: 0, correct: false, lastAnswer: '16' },
  };
  const result = buildActivityResult(lesson, states, {
    now: new Date('2026-12-04T12:00:00Z'), eventId: 'test-event',
  });
  assert.equal(result.eventId, 'test-event');
  assert.equal(result.activityId, 'visual-intelligence.pixels-rgb');
  assert.equal(result.rubricVersion, 'vi-rubric-1');
  assert.deepEqual(result.objectiveIds, ['VI-01', 'VI-02']);
  assert.equal(result.attempts, 4);
  assert.equal(result.hintsUsed, 1);
  assert.equal(result.completed, false); // one item never attempted
  assert.equal(result.outcome.score, 2);
  assert.equal(result.outcome.maxScore, 4);
  assert.equal(result.outcome.meetsMastery, false);
  assert.equal(result.recordedAt, '2026-12-04T12:00:00.000Z');

  const allRight = Object.fromEntries(lesson.check.items.map((i) => [i.id, { attempts: 1, correct: true }]));
  const done = buildActivityResult(lesson, allRight);
  assert.equal(done.completed, true);
  assert.equal(done.outcome.meetsMastery, true);
  assert.notEqual(done.eventId, buildActivityResult(lesson, allRight).eventId);
});
