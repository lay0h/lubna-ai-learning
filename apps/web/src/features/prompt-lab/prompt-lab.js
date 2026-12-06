// T12 — Prompt Lab: items, grading, progress (resume) and activity results (no DOM).
import { MAX_LENGTH, checkSafety, evaluatePrompt, gradeJustification } from './prompt-rubric.js';

/** Scored item ids of a lesson, in order. */
export function itemsOf(lesson) {
  switch (lesson.type) {
    case 'compare': return lesson.items.flatMap((i) => [`${i.id}:pick`, `${i.id}:why`]);
    case 'missing': return lesson.items.map((i) => i.id);
    case 'build': return lesson.parts.map((p) => `${lesson.id}:${p.id}`);
    case 'write': return lesson.items.map((i) => i.id);
    case 'revise': return lesson.items.flatMap((i) => [`${i.id}:improve`, `${i.id}:why`]);
    default: throw new Error(`Unknown lesson type ${lesson.type}`);
  }
}

/**
 * Grade one answer.
 * compare  `<id>:pick` answer 'a' | 'b';   `<id>:why` answer option id
 * missing  answer option id
 * build    answer option id for that part
 * write    answer is the prompt text
 * revise   `<id>:improve` answer is the revised text; `<id>:why` answer is { text, chosen: [criterion ids] }
 * Returns { correct, answer, blocked?, evaluation? }. Raw text is never part of `answer`.
 */
export function gradeItem(content, lesson, itemId, answer) {
  if (answer == null) return { correct: false, reason: 'no-answer' };
  const [baseId, part] = itemId.split(':');
  switch (lesson.type) {
    case 'compare': {
      const item = lesson.items.find((i) => i.id === baseId);
      if (part === 'pick') {
        if (!['a', 'b'].includes(answer)) return { correct: false, reason: 'unknown-option' };
        return { correct: answer === item.better, answer };
      }
      if (!item.why.some((o) => o.id === answer)) return { correct: false, reason: 'unknown-option' };
      return { correct: answer === item.whyCorrect, answer };
    }
    case 'missing': {
      const item = lesson.items.find((i) => i.id === itemId);
      if (!lesson.options.some((o) => o.id === answer)) return { correct: false, reason: 'unknown-option' };
      return { correct: answer === item.missing, answer };
    }
    case 'build': {
      const p = lesson.parts.find((x) => x.id === part);
      if (!p.options.some((o) => o.id === answer)) return { correct: false, reason: 'unknown-option' };
      return { correct: p.correct.includes(answer), answer };
    }
    case 'write': {
      const item = lesson.items.find((i) => i.id === itemId);
      const evaluation = evaluatePrompt(answer, content.tasks[item.task], content.rubric);
      if (!evaluation.safety.ok) return { correct: false, blocked: evaluation.safety.reason, evaluation };
      return { correct: evaluation.complete, answer: summary(evaluation), evaluation };
    }
    case 'revise': {
      const task = content.tasks[lesson.task];
      const before = evaluatePrompt(lesson.before, task, content.rubric);
      if (part === 'improve') {
        const after = evaluatePrompt(answer, task, content.rubric);
        if (!after.safety.ok) return { correct: false, blocked: after.safety.reason, evaluation: after };
        return { correct: after.score > before.score, answer: summary(after), evaluation: after, before };
      }
      const after = evaluatePrompt(answer.text, task, content.rubric);
      if (!after.safety.ok) return { correct: false, blocked: after.safety.reason };
      const j = gradeJustification(before, after, answer.chosen);
      return { correct: j.correct, reason: j.reason, answer: { chosen: [...(answer.chosen ?? [])].sort(), improved: j.improved } };
    }
    default: throw new Error(`Unknown lesson type ${lesson.type}`);
  }
}

/** What we keep about a written prompt: which criteria it met, not the text itself. */
function summary(evaluation) {
  return {
    score: evaluation.score,
    max: evaluation.max,
    met: evaluation.criteria.filter((c) => c.met).map((c) => c.id),
    mismatch: evaluation.criteria.filter((c) => c.state === 'mismatch').map((c) => c.id),
  };
}

/**
 * Record an attempt. Blocked (unsafe) attempts are not recorded at all.
 * Written prompts keep a score history so revisions are visible (e.g. [1, 3, 4]).
 */
export function recordAttempt(state = {}, result) {
  if (result.blocked) return state;
  const next = {
    attempts: (state.attempts ?? 0) + 1,
    correct: Boolean(state.correct) || Boolean(result.correct),
    lastAnswer: result.answer ?? null,
  };
  if (result.answer && typeof result.answer.score === 'number') next.history = [...(state.history ?? []), result.answer.score];
  return next;
}

// ---------- Progress (resume) ----------

export const PROGRESS_VERSION = 1;

export function emptyProgress(content) {
  return { v: PROGRESS_VERSION, contentVersion: content.version, items: {}, drafts: {} };
}

/** Saved progress from another format or content version, or unreadable data, starts fresh. Unsafe drafts are dropped. */
export function parseProgress(raw, content) {
  if (!raw) return emptyProgress(content);
  try {
    const p = JSON.parse(raw);
    if (p?.v !== PROGRESS_VERSION || p.contentVersion !== content.version || typeof p.items !== 'object' || !p.items) {
      return emptyProgress(content);
    }
    const known = new Set(content.lessons.flatMap(itemsOf));
    const items = {};
    for (const [id, s] of Object.entries(p.items)) {
      if (!known.has(id) || !Number.isInteger(s?.attempts) || s.attempts < 0) continue;
      items[id] = { attempts: s.attempts, correct: Boolean(s.correct), lastAnswer: s.lastAnswer ?? null };
      if (Array.isArray(s.history)) items[id].history = s.history.filter(Number.isInteger);
    }
    const drafts = {};
    for (const [id, text] of Object.entries(p.drafts ?? {})) {
      if (known.has(id) && typeof text === 'string' && text.length <= MAX_LENGTH && checkSafety(text).ok) drafts[id] = text;
    }
    return { v: PROGRESS_VERSION, contentVersion: content.version, items, drafts };
  } catch {
    return emptyProgress(content);
  }
}

export const serializeProgress = (progress) => JSON.stringify(progress);

export function lessonStatus(lesson, progress) {
  const ids = itemsOf(lesson);
  const states = ids.map((id) => progress.items[id] ?? {});
  const answered = states.filter((s) => (s.attempts ?? 0) > 0).length;
  const correct = states.filter((s) => s.correct).length;
  return { answered, total: ids.length, correct, completed: answered === ids.length, meetsMastery: correct >= lesson.masteryThreshold };
}

export function resumeIndex(content, progress) {
  const i = content.lessons.findIndex((l) => !lessonStatus(l, progress).completed);
  return i === -1 ? null : i;
}

// ---------- Activity result ----------

function newEventId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return 'evt-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);
}

/**
 * One result per lesson, in the proposed docs/API_CONTRACTS.md shape (same as T02, T06, T11).
 * Written prompts are reported as rubric results and score history only: the child's text stays on the device.
 */
export function buildActivityResult(content, lesson, progress, { now = new Date(), eventId = newEventId() } = {}) {
  const items = itemsOf(lesson).map((id) => {
    const s = progress.items[id] ?? {};
    return {
      itemId: id,
      objectiveId: lesson.objectiveId,
      skill: lesson.skill,
      correct: Boolean(s.correct),
      attempts: s.attempts ?? 0,
      hintsUsed: 0,
      lastAnswer: s.lastAnswer ?? null,
      ...(s.history ? { revisions: s.history.length, scoreHistory: s.history } : {}),
    };
  });
  const status = lessonStatus(lesson, progress);
  return {
    eventId,
    activityId: lesson.activityId,
    contentVersion: content.version,
    rubricVersion: lesson.rubricVersion,
    objectiveIds: [lesson.objectiveId],
    skills: [lesson.skill],
    attempts: items.reduce((s, i) => s + i.attempts, 0),
    hintsUsed: 0,
    completed: status.completed,
    outcome: { score: status.correct, maxScore: status.total, meetsMastery: status.meetsMastery, items },
    recordedAt: now.toISOString(),
  };
}
