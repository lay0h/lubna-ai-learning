// T02 — Discover AI: pure logic (no DOM). Grading, progress (resume) and activity results.

/** Grade a choice item: answer is an option id. */
export function gradeItem(item, answer) {
  if (answer == null) return { correct: false, reason: 'no-answer' };
  if (!item.options.some((o) => o.id === answer)) return { correct: false, reason: 'unknown-option' };
  return { correct: answer === item.correctOptionId, answer };
}

/** Record one attempt. A correct answer stays correct after later retries. Returns a new state. */
export function recordAttempt(state = {}, result) {
  return {
    attempts: (state.attempts ?? 0) + 1,
    correct: Boolean(state.correct) || Boolean(result.correct),
    lastAnswer: result.answer ?? null,
  };
}

// ---------- Progress (resume) ----------

export const PROGRESS_VERSION = 1;

export function emptyProgress(content) {
  return { v: PROGRESS_VERSION, contentVersion: content.version, items: {}, reported: {} };
}

/**
 * Read saved progress. Anything unreadable, from another progress format or another
 * content version starts fresh, so a content update can never mix old and new answers.
 */
export function parseProgress(raw, content) {
  if (!raw) return emptyProgress(content);
  try {
    const p = JSON.parse(raw);
    if (p?.v !== PROGRESS_VERSION || p.contentVersion !== content.version || typeof p.items !== 'object' || !p.items) {
      return emptyProgress(content);
    }
    const known = new Set(content.activities.flatMap((a) => a.items.map((i) => i.id)));
    const items = {};
    for (const [id, s] of Object.entries(p.items)) {
      if (known.has(id) && Number.isInteger(s?.attempts) && s.attempts >= 0) {
        items[id] = { attempts: s.attempts, correct: Boolean(s.correct), lastAnswer: s.lastAnswer ?? null };
      }
    }
    return { v: PROGRESS_VERSION, contentVersion: content.version, items, reported: { ...(p.reported ?? {}) } };
  } catch {
    return emptyProgress(content);
  }
}

export function serializeProgress(progress) {
  return JSON.stringify(progress);
}

/** { answered, total, correct, completed, meetsMastery } for one activity. */
export function activityStatus(activity, progress) {
  const states = activity.items.map((i) => progress.items[i.id] ?? {});
  const answered = states.filter((s) => (s.attempts ?? 0) > 0).length;
  const correct = states.filter((s) => s.correct).length;
  return {
    answered,
    total: activity.items.length,
    correct,
    completed: answered === activity.items.length,
    meetsMastery: correct >= activity.masteryThreshold,
  };
}

/** First activity that is not completed, or null when all are done. */
export function resumeIndex(content, progress) {
  const i = content.activities.findIndex((a) => !activityStatus(a, progress).completed);
  return i === -1 ? null : i;
}

// ---------- Activity result ----------

function newEventId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return 'evt-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);
}

/**
 * Activity result following the proposed shape in docs/API_CONTRACTS.md:
 * event ID, activity + objective IDs, rubric version, attempts, hints and outcome evidence.
 * One result per activity. Completion and mastery are separate states.
 */
export function buildActivityResult(content, activity, progress, { now = new Date(), eventId = newEventId() } = {}) {
  const items = activity.items.map((item) => {
    const s = progress.items[item.id] ?? {};
    return {
      itemId: item.id,
      objectiveId: activity.objectiveId,
      correct: Boolean(s.correct),
      attempts: s.attempts ?? 0,
      hintsUsed: 0,
      lastAnswer: s.lastAnswer ?? null,
    };
  });
  const status = activityStatus(activity, progress);
  return {
    eventId,
    activityId: activity.activityId,
    contentVersion: content.version,
    rubricVersion: activity.rubricVersion,
    objectiveIds: [activity.objectiveId],
    attempts: items.reduce((s, i) => s + i.attempts, 0),
    hintsUsed: 0,
    completed: status.completed,
    outcome: { score: status.correct, maxScore: status.total, meetsMastery: status.meetsMastery, items },
    recordedAt: now.toISOString(),
  };
}
