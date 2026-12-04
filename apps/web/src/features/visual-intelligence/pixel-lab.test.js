// Run: cd apps/web/src/features/visual-intelligence && node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  buildActivityResult,
  channelDistance,
  clampChannel,
  downsampleBox,
  getBlock,
  getPixel,
  gradeItem,
  makeColor,
  matchesTarget,
  pixelCount,
  pointerToPixel,
  recordAttempt,
  toHex,
  zoomWindow,
} from './pixel-lab.js';
import { lesson } from './lesson.v1.js';

/** Test image with known colours: pixel (x, y) = (x*10, y*10, 7). */
function knownImage(w, h) {
  const data = new Uint8ClampedArray(w * h * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    data.set([x * 10, y * 10, 7, 255], (y * w + x) * 4);
  }
  return { width: w, height: h, data };
}

test('RGB boundaries are clamped to 0–255 whole numbers', () => {
  for (const [input, out] of [[-1, 0], [0, 0], [255, 255], [256, 255], [12.6, 13], ['200', 200], ['abc', 0], [NaN, 0], [Infinity, 0]]) {
    assert.equal(clampChannel(input), out, `clampChannel(${input})`);
  }
  assert.equal(toHex(makeColor(255, 204, 0)), '#ffcc00');
});

test('pixel extraction: colour and coordinates match a known image', () => {
  const img = knownImage(8, 8);
  assert.deepEqual(getPixel(img, 0, 0), { r: 0, g: 0, b: 7 });
  assert.deepEqual(getPixel(img, 3, 5), { r: 30, g: 50, b: 7 });
  assert.deepEqual(getPixel(img, 7, 7), { r: 70, g: 70, b: 7 });
  assert.throws(() => getPixel(img, 8, 0), RangeError);
  assert.throws(() => getPixel(img, -1, 0), RangeError);
  assert.throws(() => getPixel({ width: 2, height: 2, data: new Uint8ClampedArray(3) }, 0, 0));
  const block = getBlock(img, 2, 1, 3, 2);
  assert.equal(block.length, 2);
  assert.equal(block[0].length, 3);
  assert.deepEqual(block[1][2], { r: 40, g: 20, b: 7 });
});

test('zoom window keeps the selected pixel in view and stays inside the image', () => {
  assert.deepEqual(zoomWindow(128, 1, { x: 5, y: 5 }), { x: 0, y: 0, size: 128 });
  assert.deepEqual(zoomWindow(128, 8, { x: 64, y: 64 }), { x: 57, y: 57, size: 16 });
  assert.deepEqual(zoomWindow(128, 8, { x: 0, y: 127 }), { x: 0, y: 112, size: 16 });
  for (const z of [1, 2, 4, 8]) for (const c of [0, 31, 64, 127]) {
    const w = zoomWindow(128, z, { x: c, y: c });
    assert.ok(c >= w.x && c < w.x + w.size, `pixel ${c} visible at ${z}×`);
    assert.ok(w.x >= 0 && w.x + w.size <= 128);
  }
  assert.throws(() => zoomWindow(128, 3, { x: 0, y: 0 }), RangeError);
});

test('pointer → pixel matches at every zoom and ignores devicePixelRatio', () => {
  const rect = { left: 100, top: 50, width: 400, height: 400 }; // CSS pixels
  const at1 = zoomWindow(128, 1, { x: 64, y: 64 });
  assert.deepEqual(pointerToPixel({ clientX: 100, clientY: 50 }, rect, at1, 128), { x: 0, y: 0 });
  assert.deepEqual(pointerToPixel({ clientX: 499.9, clientY: 449.9 }, rect, at1, 128), { x: 127, y: 127 });
  const at8 = zoomWindow(128, 8, { x: 64, y: 64 }); // shows 57..72
  // 16 source pixels over 400 css px = 25 px each; middle of the 8th cell
  assert.deepEqual(pointerToPixel({ clientX: 100 + 7 * 25 + 12, clientY: 50 + 12 }, rect, at8, 128), { x: 64, y: 57 });
  // outside the canvas is clamped inside the image
  assert.deepEqual(pointerToPixel({ clientX: 0, clientY: 9999 }, rect, at1, 128), { x: 0, y: 127 });
});

test('resolution: right size and pixel count, every level from the original', () => {
  const img = knownImage(16, 16);
  for (const s of [1, 2, 4, 8, 16]) {
    const d = downsampleBox(img, s);
    assert.equal(d.width, s);
    assert.equal(d.data.length, pixelCount(s) * 4);
  }
  // 16 → 2: each output pixel averages an 8×8 block
  const two = downsampleBox(img, 2);
  assert.deepEqual(getPixel(two, 0, 0), { r: 35, g: 35, b: 7 });
  assert.deepEqual(getPixel(two, 1, 1), { r: 115, g: 115, b: 7 });
  // same size returns the same pixels
  assert.deepEqual([...downsampleBox(img, 16).data], [...img.data]);
  assert.equal(pixelCount(32), 1024);
  assert.throws(() => downsampleBox(img, 17), RangeError);
  assert.throws(() => downsampleBox(img, 0), RangeError);
});

test('colour lab targets use ±5 per channel', () => {
  const [yellow, cyan, white] = lesson.colourLab.targets;
  assert.equal(gradeItem(yellow, { r: 250, g: 255, b: 5 }).correct, true);
  assert.equal(gradeItem(yellow, { r: 249, g: 255, b: 0 }).correct, false);
  assert.equal(gradeItem(cyan, { r: 0, g: 255, b: 255 }).correct, true);
  assert.equal(gradeItem(cyan, { r: 255, g: 255, b: 0 }).correct, false);
  assert.equal(gradeItem(white, { r: 255, g: 252, b: 251 }).correct, true);
  assert.equal(gradeItem(white, null).reason, 'no-answer');
  assert.equal(channelDistance({ r: 0, g: 0, b: 0 }, { r: 3, g: 9, b: 1 }), 9);
  assert.ok(matchesTarget({ r: 1, g: 1, b: 1 }, { r: 0, g: 0, b: 0 }, 1));
});

test('attempts are counted and a correct answer stays correct after retries', () => {
  let s = recordAttempt(undefined, { correct: false, answer: 'a' });
  s = recordAttempt(s, { correct: true, answer: 'b' });
  s = recordAttempt(s, { correct: false, answer: 'c' });
  assert.deepEqual({ attempts: s.attempts, correct: s.correct, lastAnswer: s.lastAnswer }, { attempts: 3, correct: true, lastAnswer: 'c' });
});

test('lesson content is well-formed', () => {
  assert.deepEqual(lesson.screens.map((s) => s.id),
    ['through-eyes', 'pixel-discovery', 'colour-lab', 'resolution', 'skill-unlocked']);
  assert.deepEqual(lesson.resolution.levels, [4, 8, 16, 32, 64]);
  assert.deepEqual(lesson.colourLab.targets.map((t) => t.name), ['أصفر', 'سماوي', 'أبيض']);
  assert.equal(lesson.assessment.items.length, 3);
  assert.equal(lesson.assessment.masteryThreshold, 3);
  for (const z of lesson.pixelDiscovery.zoomLevels) assert.equal(128 % z, 0);
  const objectiveIds = new Set(lesson.objectives.map((o) => o.id));
  const ids = new Set();
  for (const item of [...lesson.practiceItems, ...lesson.assessment.items]) {
    assert.ok(!ids.has(item.id), `duplicate id ${item.id}`);
    ids.add(item.id);
    assert.ok(objectiveIds.has(item.objectiveId), `${item.id} unknown objective`);
    if (item.type === 'choice') assert.ok(item.options.some((o) => o.id === item.correctOptionId));
  }
  for (const id of objectiveIds) {
    assert.ok(lesson.assessment.items.some((i) => i.objectiveId === id), `objective ${id} not assessed`);
  }
});

test('activity result: assessment decides mastery (3/3), practice is evidence only', () => {
  const allAssessed = (correct) => Object.fromEntries(
    lesson.assessment.items.map((i, k) => [i.id, { attempts: 2, hintsUsed: 0, correct: correct[k] }]));
  const evidence = {
    practice: { 'mix-yellow': { attempts: 3, hintsUsed: 2, correct: true },
      'resolution-guess': { attempts: 2, correct: true, correctAtSize: 16 } },
    assessment: allAssessed([true, true, false]),
  };
  const r = buildActivityResult(lesson, evidence, { now: new Date('2026-12-04T12:00:00Z'), eventId: 'e1' });
  assert.equal(r.eventId, 'e1');
  assert.equal(r.activityId, 'visual-intelligence.g4.l01-how-ai-sees');
  assert.deepEqual(r.objectiveIds, ['VI-01', 'VI-02', 'VI-03']);
  assert.equal(r.completed, true);
  assert.equal(r.outcome.score, 2);
  assert.equal(r.outcome.meetsMastery, false);
  assert.equal(r.outcome.skillCandidate, null);
  assert.equal(r.attempts, 3 + 2 + 6);
  assert.equal(r.hintsUsed, 2);
  assert.equal(r.outcome.practice.find((p) => p.itemId === 'resolution-guess').correctAtSize, 16);
  assert.equal(r.recordedAt, '2026-12-04T12:00:00.000Z');

  const full = buildActivityResult(lesson, { assessment: allAssessed([true, true, true]) });
  assert.equal(full.outcome.meetsMastery, true);
  assert.equal(full.outcome.skillCandidate, 'pixel_vision');

  const none = buildActivityResult(lesson, {});
  assert.equal(none.completed, false);
  assert.equal(none.outcome.score, 0);
});
