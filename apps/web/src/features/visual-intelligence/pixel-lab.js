// T06 — Visual Intelligence Foundations: pure logic (no DOM).
// Images use the same shape as Canvas ImageData: { width, height, data: RGBA bytes }.
// Kept framework-free so it can move into whichever web stack the team picks.

export const CHANNEL_MIN = 0;
export const CHANNEL_MAX = 255;

/** Clamp any input to a whole number in 0–255. Invalid input becomes 0. */
export function clampChannel(value) {
  const n = Math.round(Number(value));
  if (!Number.isFinite(n)) return CHANNEL_MIN;
  return Math.min(CHANNEL_MAX, Math.max(CHANNEL_MIN, n));
}

export function makeColor(r, g, b) {
  return { r: clampChannel(r), g: clampChannel(g), b: clampChannel(b) };
}

export function toHex({ r, g, b }) {
  return '#' + [r, g, b].map((c) => clampChannel(c).toString(16).padStart(2, '0')).join('');
}

export function toCss(color) {
  const { r, g, b } = makeColor(color.r, color.g, color.b);
  return `rgb(${r}, ${g}, ${b})`;
}

/** Largest single-channel difference ("each number within ±N"). */
export function channelDistance(a, b) {
  return Math.max(Math.abs(a.r - b.r), Math.abs(a.g - b.g), Math.abs(a.b - b.b));
}

export function matchesTarget(color, target, tolerance = 0) {
  return channelDistance(color, target) <= tolerance;
}

// ---------- Images ----------

function assertImage(img) {
  if (!img || !Number.isInteger(img.width) || !Number.isInteger(img.height) || img.width < 1 || img.height < 1) {
    throw new Error('Invalid image size');
  }
  if (!img.data || img.data.length !== img.width * img.height * 4) throw new Error('Image data length mismatch');
}

/** RGB of pixel (x, y), counted from the top-left corner, starting at 0. Alpha is ignored. */
export function getPixel(img, x, y) {
  assertImage(img);
  if (!Number.isInteger(x) || !Number.isInteger(y) || x < 0 || y < 0 || x >= img.width || y >= img.height) {
    throw new RangeError('Pixel outside image');
  }
  const i = (y * img.width + x) * 4;
  return { r: img.data[i], g: img.data[i + 1], b: img.data[i + 2] };
}

/** A block of pixels as rows of colours, e.g. for the "Through AI Eyes" number table. */
export function getBlock(img, x0, y0, w, h) {
  const rows = [];
  for (let y = y0; y < y0 + h; y++) {
    const row = [];
    for (let x = x0; x < x0 + w; x++) row.push(getPixel(img, x, y));
    rows.push(row);
  }
  return rows;
}

export function pixelCount(width, height = width) {
  return width * height;
}

/**
 * Shrink an image to size×size by averaging each block of source pixels (box filter).
 * Every level is made from the original, never from a previous smaller level.
 * Deterministic, so the same source always gives the same numbers.
 */
export function downsampleBox(img, size) {
  assertImage(img);
  if (!Number.isInteger(size) || size < 1 || size > Math.min(img.width, img.height)) {
    throw new RangeError('Target size must be 1…source size');
  }
  const out = new Uint8ClampedArray(size * size * 4);
  for (let ty = 0; ty < size; ty++) {
    const y0 = Math.floor((ty * img.height) / size);
    const y1 = Math.floor(((ty + 1) * img.height) / size);
    for (let tx = 0; tx < size; tx++) {
      const x0 = Math.floor((tx * img.width) / size);
      const x1 = Math.floor(((tx + 1) * img.width) / size);
      let r = 0, g = 0, b = 0, a = 0, n = 0;
      for (let y = y0; y < y1; y++) {
        for (let x = x0; x < x1; x++) {
          const i = (y * img.width + x) * 4;
          r += img.data[i]; g += img.data[i + 1]; b += img.data[i + 2]; a += img.data[i + 3]; n++;
        }
      }
      const o = (ty * size + tx) * 4;
      out[o] = Math.round(r / n); out[o + 1] = Math.round(g / n);
      out[o + 2] = Math.round(b / n); out[o + 3] = Math.round(a / n);
    }
  }
  return { width: size, height: size, data: out };
}

// ---------- Zoom view (Pixel Discovery) ----------

/**
 * Which part of the source a zoomed view shows. The view keeps `center` in the middle
 * where possible and never shows space outside the image.
 * Returns { x, y, size } in source pixels (whole numbers).
 */
export function zoomWindow(imageSize, zoom, center) {
  if (!Number.isInteger(zoom) || zoom < 1 || imageSize % zoom !== 0) throw new RangeError('Zoom must divide image size');
  const size = imageSize / zoom;
  const clamp = (v) => Math.min(imageSize - size, Math.max(0, v));
  return {
    x: clamp(Math.round(center.x + 0.5 - size / 2)),
    y: clamp(Math.round(center.y + 0.5 - size / 2)),
    size,
  };
}

/**
 * Turn a pointer position into a source pixel.
 * pointer: { clientX, clientY }; rect: the canvas getBoundingClientRect(); win: zoomWindow().
 * Uses CSS sizes, so devicePixelRatio does not change the result. Result is clamped inside the image.
 */
export function pointerToPixel(pointer, rect, win, imageSize) {
  const fx = (pointer.clientX - rect.left) / rect.width;
  const fy = (pointer.clientY - rect.top) / rect.height;
  const clamp = (v) => Math.min(imageSize - 1, Math.max(0, v));
  return {
    x: clamp(Math.floor(win.x + fx * win.size)),
    y: clamp(Math.floor(win.y + fy * win.size)),
  };
}

// ---------- Grading and results ----------

/**
 * Grade one item.
 * mix:    answer is { r, g, b }, correct when every channel is within item.tolerance of item.target
 * choice: answer is an option id
 */
export function gradeItem(item, answer) {
  if (answer == null) return { correct: false, reason: 'no-answer' };
  if (item.type === 'mix') {
    const color = makeColor(answer.r, answer.g, answer.b);
    return { correct: matchesTarget(color, item.target, item.tolerance ?? 0), answer: color };
  }
  if (item.type === 'choice') {
    return { correct: answer === item.correctOptionId, answer };
  }
  throw new Error(`Unknown item type: ${item.type}`);
}

/** Record one attempt on an item state { attempts, hintsUsed, correct, lastAnswer }. Returns a new state. */
export function recordAttempt(state = {}, result) {
  return {
    attempts: (state.attempts ?? 0) + 1,
    hintsUsed: state.hintsUsed ?? 0,
    // Once correct, stays correct: a later slip does not take it away.
    correct: Boolean(state.correct) || Boolean(result.correct),
    lastAnswer: result.answer ?? null,
    ...(result.extra ?? {}),
  };
}

function newEventId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return 'evt-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);
}

function summariseItems(items, states) {
  return items.map((item) => {
    const s = states[item.id] ?? {};
    return {
      itemId: item.id,
      objectiveId: item.objectiveId ?? null,
      correct: Boolean(s.correct),
      attempts: s.attempts ?? 0,
      hintsUsed: s.hintsUsed ?? 0,
      lastAnswer: s.lastAnswer ?? null,
      ...(s.correctAtSize != null ? { correctAtSize: s.correctAtSize } : {}),
    };
  });
}

/**
 * Activity result following the proposed shape in docs/API_CONTRACTS.md
 * (event ID, activity + objective IDs, rubric version, attempts, hints, outcome evidence).
 * Practice (labs) and the Skill Unlocked assessment are reported separately; only the
 * assessment decides mastery. The platform, not this activity, grants the reward.
 */
export function buildActivityResult(lesson, { practice = {}, assessment = {} }, { now = new Date(), eventId = newEventId() } = {}) {
  const practiceItems = summariseItems(lesson.practiceItems, practice);
  const assessmentItems = summariseItems(lesson.assessment.items, assessment);
  const all = [...practiceItems, ...assessmentItems];
  const score = assessmentItems.filter((i) => i.correct).length;
  const maxScore = assessmentItems.length;
  const meetsMastery = score >= lesson.assessment.masteryThreshold;
  return {
    eventId,
    activityId: lesson.activityId,
    contentVersion: lesson.version,
    rubricVersion: lesson.assessment.rubricVersion,
    objectiveIds: lesson.objectives.map((o) => o.id),
    attempts: all.reduce((s, i) => s + i.attempts, 0),
    hintsUsed: all.reduce((s, i) => s + i.hintsUsed, 0),
    // Completion and mastery are separate states (docs/LEARNING_FRAMEWORK.md).
    completed: assessmentItems.every((i) => i.attempts > 0),
    outcome: {
      score,
      maxScore,
      meetsMastery,
      skillCandidate: meetsMastery ? lesson.assessment.skillId : null,
      practice: practiceItems,
      assessment: assessmentItems,
    },
    recordedAt: now.toISOString(),
  };
}
