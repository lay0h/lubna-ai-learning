// T17 — Final mission logic: grading, resume, poster and the mission result (no DOM).
// The mission never needs the camera: nothing here reads engagement signals.

export const MISSION_PROGRESS_VERSION = 1;

export const missionItems = (mission) => mission.steps.flatMap((s) => s.items.map((i) => ({ ...i, stepId: s.id })));

export function gradeMissionItem(mission, itemId, answer) {
  const item = missionItems(mission).find((i) => i.id === itemId);
  if (!item) throw new Error(`Unknown mission item ${itemId}`);
  if (answer == null) return { correct: false, reason: 'no-answer' };
  const step = mission.steps.find((s) => s.id === item.stepId);
  const allowed = (item.options ?? step.verdicts).map((o) => o.id);
  if (!allowed.includes(answer)) return { correct: false, reason: 'unknown-option' };
  return { correct: answer === item.correct, answer };
}

export function recordMissionAttempt(state = {}, result) {
  if (result.reason) return state;
  return {
    attempts: (state.attempts ?? 0) + 1,
    correct: Boolean(state.correct) || Boolean(result.correct),
    lastAnswer: result.answer ?? null,
  };
}

export function emptyMissionProgress(mission) {
  return { v: MISSION_PROGRESS_VERSION, contentVersion: mission.version, items: {} };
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
      if (known.has(id) && Number.isInteger(s?.attempts) && s.attempts >= 0) {
        items[id] = { attempts: s.attempts, correct: Boolean(s.correct), lastAnswer: s.lastAnswer ?? null };
      }
    }
    return { v: MISSION_PROGRESS_VERSION, contentVersion: mission.version, items };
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
 * The poster built from the student's own choices: the chosen title colour and only the facts
 * they judged correctly as supported. Returns null until the mission is finished.
 */
export function buildPoster(mission, progress) {
  if (resumeStep(mission, progress) !== null) return null;
  const pictureStep = mission.steps.find((s) => s.id === 'picture');
  const colourItem = pictureStep.items.find((i) => i.id === 'picture:colour');
  const colour = colourItem.options.find((o) => o.id === colourItem.correct).rgb;
  const checkStep = mission.steps.find((s) => s.id === 'check');
  const facts = checkStep.items.filter((i) => i.correct === 'supported').map((i) => i.prompt);
  const removed = checkStep.items.filter((i) => i.correct !== 'supported').map((i) => ({ text: i.prompt, verdict: i.correct }));
  return { heading: mission.poster.heading, colour, facts, removed, credit: mission.poster.credit };
}

function newEventId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return 'evt-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);
}

/** The mission result in the shared activity-result shape, with the T13 skill and world of every item. */
export function buildMissionResult(mission, progress, { now = new Date(), eventId = newEventId() } = {}) {
  const items = missionItems(mission).map((i) => {
    const s = progress.items[i.id] ?? {};
    return {
      itemId: i.id, world: mission.steps.find((st) => st.id === i.stepId).world, skillId: i.skillId,
      correct: Boolean(s.correct), attempts: s.attempts ?? 0, hintsUsed: 0, lastAnswer: s.lastAnswer ?? null,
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
