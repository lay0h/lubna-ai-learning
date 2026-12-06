// COPY of T17 progress logic (apps/web/src/features/progress-mission/progress.js, PR #26), so the teacher
// view counts completion and mastery exactly as the student sees them. When both are merged, import it
// from one shared place instead of keeping two copies.
//
// T17 — Student progress: collect activity results, summarise them, and derive achievements (no DOM).
// Rules: completion and mastery are separate; only recorded results are shown; nothing is estimated.

// ---------- Recorded results ----------

/** A result is usable when it has the fields of the shared activity-result shape (docs/API_CONTRACTS.md). */
export function isValidResult(r) {
  return Boolean(
    r && typeof r === 'object'
    && typeof r.eventId === 'string' && r.eventId
    && typeof r.activityId === 'string' && r.activityId
    && typeof r.completed === 'boolean'
    && typeof r.recordedAt === 'string' && !Number.isNaN(Date.parse(r.recordedAt))
    && r.outcome && Number.isInteger(r.outcome.score) && Number.isInteger(r.outcome.maxScore)
    && r.outcome.maxScore > 0 && r.outcome.score >= 0 && r.outcome.score <= r.outcome.maxScore
    && typeof r.outcome.meetsMastery === 'boolean',
  );
}

/**
 * Add a result to a list of records: invalid results and replayed event IDs are ignored,
 * and only the latest result per activity is kept (by recordedAt, then eventId).
 * Returns a new array; the input is not changed.
 */
export function addRecord(records, result) {
  if (!isValidResult(result)) return records;
  if (records.some((r) => r.eventId === result.eventId)) return records;
  const current = records.find((r) => r.activityId === result.activityId);
  if (current) {
    const newer = Date.parse(result.recordedAt) > Date.parse(current.recordedAt)
      || (result.recordedAt === current.recordedAt && result.eventId > current.eventId);
    if (!newer) return records;
  }
  return [...records.filter((r) => r.activityId !== result.activityId), result];
}

export function recordsFrom(results) {
  return (results ?? []).reduce(addRecord, []);
}

// ---------- First try vs now ----------

/**
 * Compare the first try with now for one record, using only the per-item evidence it contains.
 * firstTry = items right on the first attempt; now = items right by the end. Items never attempted are left out.
 * Returns null when the record has no item evidence (nothing to compare).
 */
export function firstTryVsNow(record) {
  const items = (record.outcome.items ?? []).filter((i) => (i.attempts ?? 0) > 0);
  if (items.length === 0) return null;
  return {
    firstTry: items.filter((i) => i.correct && i.attempts === 1).length,
    now: items.filter((i) => i.correct).length,
    total: items.length,
  };
}

/** For written prompts (T12): first and last rubric score of each item with a score history. */
export function scoreGrowth(record) {
  return (record.outcome.items ?? [])
    .filter((i) => Array.isArray(i.scoreHistory) && i.scoreHistory.length > 0)
    .map((i) => ({ itemId: i.itemId, first: i.scoreHistory[0], last: i.scoreHistory.at(-1), revisions: i.scoreHistory.length }));
}

// ---------- T13 estimates ----------

/** Provisional threshold, the usual Bayesian Knowledge Tracing convention. To be agreed with T13. */
export const MASTERY_PROBABILITY = 0.95;

/** Words for a T13 estimate, so children never see a raw percentage (teachers can, in T16). */
export function estimateLevel(p) {
  if (p >= MASTERY_PROBABILITY) return { id: 'secure', text: 'متمكّن' };
  if (p >= 0.6) return { id: 'growing', text: 'في الطريق' };
  return { id: 'practice', text: 'يحتاج تدريبًا أكثر' };
}

// ---------- Summaries ----------

/**
 * Summarise recorded results for the catalog.
 * Lesson status: 'not-started' (no record) | 'in-progress' (record, not completed) | 'completed'.
 * `mastered` comes from the activity's own rubric (outcome.meetsMastery), only for recorded results.
 * `estimates` (optional) are T13 skill estimates: { [skillId]: { mastery_probability, independent_observations } };
 * an estimate is shown only when it rests on at least one independent observation.
 */
export function summarize(catalog, records, estimates = {}) {
  const byActivity = new Map(records.map((r) => [r.activityId, r]));
  const worlds = catalog.worlds.map((w) => {
    const lessons = w.lessons.map((l) => {
      const r = byActivity.get(l.activityId);
      const skills = l.skillIds
        .map((id) => ({ id, estimate: estimates[id] }))
        .filter((s) => s.estimate && Number.isInteger(s.estimate.independent_observations) && s.estimate.independent_observations > 0
          && typeof s.estimate.mastery_probability === 'number')
        .map((s) => ({
          id: s.id,
          probability: s.estimate.mastery_probability,
          observations: s.estimate.independent_observations,
          level: estimateLevel(s.estimate.mastery_probability),
        }));
      if (!r) return { ...l, status: 'not-started', mastered: false, masterySource: null, record: null, compare: null, growth: [], skills };
      // Mastery: T13's estimate when it exists for this lesson's skills (the track asks to use T13 mastery);
      // otherwise the activity's own rubric. Either way only for a recorded result.
      const fromT13 = skills.length > 0;
      return {
        ...l,
        status: r.completed ? 'completed' : 'in-progress',
        mastered: fromT13 ? skills.every((k) => k.probability >= MASTERY_PROBABILITY) : r.outcome.meetsMastery,
        masterySource: fromT13 ? 't13' : 'activity',
        score: r.outcome.score,
        maxScore: r.outcome.maxScore,
        recordedAt: r.recordedAt,
        record: r,
        compare: firstTryVsNow(r),
        growth: scoreGrowth(r),
        skills,
      };
    });
    const count = (pred) => lessons.filter(pred).length;
    return {
      id: w.id,
      title: w.title,
      lessons,
      total: lessons.length,
      started: count((l) => l.status !== 'not-started'),
      completed: count((l) => l.status === 'completed'),
      mastered: count((l) => l.mastered),
    };
  });
  const sum = (k) => worlds.reduce((s, w) => s + w[k], 0);
  return {
    worlds,
    total: sum('total'),
    started: sum('started'),
    completed: sum('completed'),
    mastered: sum('mastered'),
    hasAnyRecord: records.some((r) => worlds.some((w) => w.lessons.some((l) => l.activityId === r.activityId))
      || r.activityId === catalog.missionActivityId || r.activityId.startsWith('check.')),
    mission: byActivity.get(catalog.missionActivityId) ?? null,
  };
}

// ---------- Achievements ----------

/** Which achievements are earned. Every rule reads recorded results only. */
export function achievements(catalog, summary) {
  const world = (id) => summary.worlds.find((w) => w.id === id);
  const lesson = (activityId) => summary.worlds.flatMap((w) => w.lessons).find((l) => l.activityId === activityId);
  const rules = {
    'first-step': () => summary.completed >= 1,
    explorer: () => summary.worlds.every((w) => w.completed >= 1),
    'world-discover_ai': () => world('discover_ai').completed === world('discover_ai').total,
    'world-visual_intelligence': () => lesson('visual-intelligence.g4.l01-how-ai-sees')?.mastered === true,
    'world-ai_detective': () => lesson('ai-detective.secret-case')?.status === 'completed',
    'world-prompt_lab': () => ['prompt-lab.prompt-coach', 'prompt-lab.refine-compare'].every((id) => lesson(id)?.mastered === true),
    mission: () => summary.mission?.completed === true,
  };
  return catalog.achievements.map((a) => ({ ...a, earned: Boolean(rules[a.id]?.()) }));
}

// ---------- Pre/post checks ----------

export const checkActivityId = (worldId, form) => `check.${worldId}.${form}`;

/** Grade a pre or post form. answers: { [questionId]: optionId }. Every question must be answered. */
export function gradeCheck(questions, answers) {
  const items = questions.map((q) => ({
    itemId: q.id, correct: answers?.[q.id] === q.correct, attempts: answers?.[q.id] == null ? 0 : 1, hintsUsed: 0, lastAnswer: answers?.[q.id] ?? null,
  }));
  return { items, complete: items.every((i) => i.attempts === 1), score: items.filter((i) => i.correct).length, max: items.length };
}

function newEventId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return 'evt-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);
}

/** The check as a result in the shared shape (one attempt per question: a check is not practice). */
export function buildCheckResult(checks, worldId, form, answers, { now = new Date(), eventId = newEventId() } = {}) {
  const g = gradeCheck(checks.worlds[worldId][form], answers);
  return {
    eventId,
    activityId: checkActivityId(worldId, form),
    contentVersion: checks.version,
    rubricVersion: checks.rubricVersion,
    objectiveIds: [],
    attempts: g.items.reduce((s, i) => s + i.attempts, 0),
    hintsUsed: 0,
    completed: g.complete,
    outcome: { score: g.score, maxScore: g.max, meetsMastery: g.score === g.max, items: g.items },
    recordedAt: now.toISOString(),
  };
}

/**
 * Before/after for each world, from recorded check results only.
 * The pre check is offered only while the world has no recorded lesson result and no pre check;
 * the post check once at least one lesson in the world is completed and no post check exists yet.
 */
export function prePost(checks, summary, records) {
  const byId = new Map(records.map((r) => [r.activityId, r]));
  return Object.fromEntries(summary.worlds.filter((w) => checks.worlds[w.id]).map((w) => {
    const pre = byId.get(checkActivityId(w.id, 'pre')) ?? null;
    const post = byId.get(checkActivityId(w.id, 'post')) ?? null;
    return [w.id, {
      pre: pre && { score: pre.outcome.score, max: pre.outcome.maxScore },
      post: post && { score: post.outcome.score, max: post.outcome.maxScore },
      canTakePre: !pre && w.started === 0,
      canTakePost: !post && w.completed >= 1,
    }];
  }));
}

// ---------- Avatar accessories ----------

/** Accessories for Lubna unlocked by earned achievements (IDs from the T01/T03 avatar). */
export function unlockedAccessories(earnedList) {
  return [...new Set(earnedList.filter((a) => a.earned && a.accessory).map((a) => a.accessory))];
}
