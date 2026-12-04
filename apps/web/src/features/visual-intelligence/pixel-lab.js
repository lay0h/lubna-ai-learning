// T06 — Visual Intelligence Foundations: pure logic (no DOM).
// Kept framework-free so it can move into whichever web stack the team picks.

export const CHANNEL_MIN = 0;
export const CHANNEL_MAX = 255;

/** Clamp any input to a whole number in 0–255. Invalid input becomes 0. */
export function clampChannel(value) {
  const n = Math.round(Number(value));
  if (!Number.isFinite(n)) return CHANNEL_MIN;
  return Math.min(CHANNEL_MAX, Math.max(CHANNEL_MIN, n));
}

/** Return a new, valid { r, g, b } color. */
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

export function sameColor(a, b) {
  return a.r === b.r && a.g === b.g && a.b === b.b;
}

/**
 * Build a grid from rows of palette keys, e.g. ["..ss..", ...] with
 * palette { ".": {r,g,b}, "s": {r,g,b} }.
 */
export function gridFromPattern(pattern, palette) {
  if (!Array.isArray(pattern) || pattern.length === 0) throw new Error('Pattern must have rows');
  const width = pattern[0].length;
  return pattern.map((row, r) => {
    if (row.length !== width) throw new Error(`Row ${r} has a different width`);
    return [...row].map((key) => {
      const c = palette[key];
      if (!c) throw new Error(`Unknown palette key "${key}" in row ${r}`);
      return makeColor(c.r, c.g, c.b);
    });
  });
}

export function gridSize(grid) {
  return { rows: grid.length, cols: grid[0]?.length ?? 0 };
}

/** Return a new grid with one pixel changed. The original is not modified. */
export function setPixel(grid, row, col, color) {
  const { rows, cols } = gridSize(grid);
  if (row < 0 || row >= rows || col < 0 || col >= cols) throw new RangeError('Pixel outside grid');
  return grid.map((line, r) =>
    r === row ? line.map((px, c) => (c === col ? makeColor(color.r, color.g, color.b) : px)) : line
  );
}

/** Largest single-channel difference: easy to explain to a child ("each number within X"). */
export function channelDistance(a, b) {
  return Math.max(Math.abs(a.r - b.r), Math.abs(a.g - b.g), Math.abs(a.b - b.b));
}

export function matchesTarget(color, target, tolerance = 0) {
  return channelDistance(color, target) <= tolerance;
}

/**
 * Grade one check item against the lesson rubric.
 * mix:    answer is { r, g, b }
 * choice: answer is an option id
 */
export function gradeItem(item, answer) {
  if (item.type === 'mix') {
    if (!answer) return { correct: false, reason: 'no-answer' };
    const color = makeColor(answer.r, answer.g, answer.b);
    return { correct: matchesTarget(color, item.target, item.tolerance ?? 0), answer: color };
  }
  if (item.type === 'choice') {
    if (answer == null) return { correct: false, reason: 'no-answer' };
    return { correct: answer === item.correctOptionId, answer };
  }
  throw new Error(`Unknown item type: ${item.type}`);
}

function newEventId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return 'evt-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);
}

/**
 * Build the activity result described in docs/API_CONTRACTS.md:
 * event ID, activity + objective IDs, rubric version, attempts, hints and outcome evidence.
 * Proposed shape — to be confirmed with T03/T13/T15/T18.
 *
 * itemStates: { [itemId]: { attempts, hintsUsed, correct, lastAnswer } }
 */
export function buildActivityResult(lesson, itemStates, { now = new Date(), eventId = newEventId() } = {}) {
  const items = lesson.check.items.map((item) => {
    const s = itemStates[item.id] ?? {};
    return {
      itemId: item.id,
      objectiveId: item.objectiveId,
      correct: Boolean(s.correct),
      attempts: s.attempts ?? 0,
      hintsUsed: s.hintsUsed ?? 0,
      lastAnswer: s.lastAnswer ?? null,
    };
  });
  const score = items.filter((i) => i.correct).length;
  const maxScore = items.length;
  const attempted = items.filter((i) => i.attempts > 0).length;
  return {
    eventId,
    activityId: lesson.activityId,
    contentVersion: lesson.version,
    rubricVersion: lesson.check.rubricVersion,
    objectiveIds: lesson.objectives.map((o) => o.id),
    attempts: items.reduce((sum, i) => sum + i.attempts, 0),
    hintsUsed: items.reduce((sum, i) => sum + i.hintsUsed, 0),
    // Completion and mastery are kept separate on purpose (docs/LEARNING_FRAMEWORK.md).
    completed: attempted === maxScore,
    outcome: {
      score,
      maxScore,
      meetsMastery: score >= lesson.check.masteryThreshold,
      items,
    },
    recordedAt: now.toISOString(),
  };
}
