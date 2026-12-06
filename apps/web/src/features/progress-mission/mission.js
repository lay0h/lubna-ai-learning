// T17 — Final mission logic: grading, the simulated reply, resume, poster and the mission result (no DOM).
// The mission never needs the camera: nothing here reads engagement signals.
import { MAX_LENGTH, checkSafety, evaluatePrompt, simulateReply } from './prompt-check.js';

export const MISSION_PROGRESS_VERSION = 2;

export const missionItems = (mission) => mission.steps.flatMap((s) => s.items.map((i) => ({ ...i, stepId: s.id })));
const stepOf = (mission, id) => mission.steps.find((s) => s.id === id);

/** Options a choice item accepts. */
function optionsFor(step, item) {
  if (item.type === 'verdict') return step.verdicts;
  if (item.type === 'evidence') return [...step.cards, step.noCard];
  return item.options;
}

/** Expected answer of a choice item. */
export function expected(step, item) {
  if (item.type === 'verdict') return step.claims.find((c) => c.id === item.claim).verdict;
  if (item.type === 'evidence') return step.claims.find((c) => c.id === item.claim).evidenceId ?? step.noCard.id;
  return item.correct;
}

/**
 * Grade one item. Written prompts return { correct, answer: { score, max, met }, evaluation } and never
 * keep the text; unsafe text returns { reason: 'blocked', blocked }.
 */
export function gradeMissionItem(mission, itemId, answer) {
  const item = missionItems(mission).find((i) => i.id === itemId);
  if (!item) throw new Error(`Unknown mission item ${itemId}`);
  if (answer == null) return { correct: false, reason: 'no-answer' };
  const step = stepOf(mission, item.stepId);
  if (item.type === 'write') {
    const evaluation = evaluatePrompt(answer, step.task, mission.rubric);
    if (!evaluation.safety.ok) return { correct: false, reason: 'blocked', blocked: evaluation.safety.reason, evaluation };
    return {
      correct: evaluation.complete,
      answer: { score: evaluation.score, max: evaluation.max, met: evaluation.criteria.filter((c) => c.met).map((c) => c.id) },
      evaluation,
    };
  }
  if (!optionsFor(step, item).some((o) => o.id === answer)) return { correct: false, reason: 'unknown-option' };
  return { correct: answer === expected(step, item), answer };
}

/** The reply the simulated assistant shows for a prompt: the 3 claims once the prompt is clear (T12 rules before that). */
export function missionReply(mission, text) {
  const step = stepOf(mission, 'ask');
  const evaluation = evaluatePrompt(text, step.task, mission.rubric);
  if (!evaluation.safety.ok) return null;
  if (evaluation.complete) return { kind: 'answer', lines: stepOf(mission, 'check').claims.map((c) => c.text), overflow: false, onTopic: true, simple: true, evaluation };
  return { ...simulateReply(step.task, evaluation), evaluation };
}

/** Record an attempt. Blocked, empty or unknown answers are not recorded. Written prompts keep a score history. */
export function recordMissionAttempt(state = {}, result) {
  if (result.reason) return state;
  const next = { attempts: (state.attempts ?? 0) + 1, correct: Boolean(state.correct) || Boolean(result.correct), lastAnswer: result.answer ?? null };
  if (result.answer && typeof result.answer.score === 'number') next.history = [...(state.history ?? []), result.answer.score];
  return next;
}

export function emptyMissionProgress(mission) {
  return { v: MISSION_PROGRESS_VERSION, contentVersion: mission.version, items: {}, drafts: {} };
}

export function parseMissionProgress(raw, mission) {
  if (!raw) return emptyMissionProgress(mission);
  try {
    const p = JSON.parse(raw);
    if (p?.v !== MISSION_PROGRESS_VERSION || p.contentVersion !== mission.version || typeof p.items !== 'object' || !p.items) {
      return emptyMissionProgress(mission);
    }
    const known = new Set(missionItems(mission).map((i) => i.id));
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
    return { v: MISSION_PROGRESS_VERSION, contentVersion: mission.version, items, drafts };
  } catch {
    return emptyMissionProgress(mission);
  }
}

/** A step is solved when all its items are correct. */
export const stepSolved = (step, progress) => step.items.every((i) => progress.items[i.id]?.correct);

/** Index of the first step that is not solved (resume point), or null when the mission is finished. */
export function resumeStep(mission, progress) {
  const i = mission.steps.findIndex((s) => !stepSolved(s, progress));
  return i === -1 ? null : i;
}

export function missionStatus(mission, progress) {
  const items = missionItems(mission);
  const answered = items.filter((i) => (progress.items[i.id]?.attempts ?? 0) > 0).length;
  const correct = items.filter((i) => progress.items[i.id]?.correct).length;
  return { answered, correct, total: items.length, completed: answered === items.length, meetsMastery: correct >= mission.masteryThreshold };
}

/**
 * The poster built from the student's own work: the title colour they mixed and only the sentences they
 * confirmed as supported. The removed sentences are listed with the reason. Null until the mission is finished.
 */
export function buildPoster(mission, progress) {
  if (resumeStep(mission, progress) !== null) return null;
  const colourItem = stepOf(mission, 'picture').items.find((i) => i.id === 'picture:colour');
  const colour = colourItem.options.find((o) => o.id === colourItem.correct).rgb;
  const claims = stepOf(mission, 'check').claims;
  return {
    heading: mission.poster.heading,
    colour,
    facts: claims.filter((c) => c.verdict === 'supported').map((c) => c.text),
    removed: claims.filter((c) => c.verdict !== 'supported').map((c) => ({ text: c.text, verdict: c.verdict })),
    credit: mission.poster.credit,
  };
}

function newEventId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return 'evt-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);
}

/** The mission result in the shared activity-result shape, with the world and T13 skill of every item. No prompt text. */
export function buildMissionResult(mission, progress, { now = new Date(), eventId = newEventId() } = {}) {
  const items = missionItems(mission).map((i) => {
    const s = progress.items[i.id] ?? {};
    return {
      itemId: i.id, world: stepOf(mission, i.stepId).world, skillId: i.skillId,
      correct: Boolean(s.correct), attempts: s.attempts ?? 0, hintsUsed: 0, lastAnswer: s.lastAnswer ?? null,
      ...(s.history ? { scoreHistory: s.history } : {}),
    };
  });
  const st = missionStatus(mission, progress);
  return {
    eventId,
    activityId: mission.activityId,
    contentVersion: mission.version,
    rubricVersion: mission.rubricVersion,
    objectiveIds: [...new Set(items.map((i) => i.skillId))],
    attempts: items.reduce((s, i) => s + i.attempts, 0),
    hintsUsed: 0,
    completed: st.completed,
    outcome: { score: st.correct, maxScore: st.total, meetsMastery: st.meetsMastery, items },
    recordedAt: now.toISOString(),
  };
}
