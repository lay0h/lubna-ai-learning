// T17 — SAMPLE results for the standalone demo page only. They are clearly labelled on screen and
// never saved to the student's record. In the app, results come from the activities (or T03's API).

const item = (itemId, correct, attempts, extra = {}) => ({ itemId, correct, attempts, hintsUsed: 0, lastAnswer: null, ...extra });
const res = (activityId, completed, meetsMastery, items, recordedAt) => ({
  eventId: `demo-${activityId}`, activityId, contentVersion: '1.0.0', rubricVersion: 'demo', objectiveIds: [],
  attempts: items.reduce((s, i) => s + i.attempts, 0), hintsUsed: 0, completed, recordedAt,
  outcome: { score: items.filter((i) => i.correct).length, maxScore: items.length, meetsMastery, items },
});

export const demoResults = [
  res('discover-ai.ai-around-me', true, true,
    [item('a', true, 1), item('b', true, 1), item('c', true, 2), item('d', true, 1), item('e', true, 1), item('f', true, 3), item('g', true, 1), item('h', true, 1)],
    '2026-12-01T09:00:00Z'),
  res('discover-ai.human-vs-ai', true, false,
    [item('a', true, 1), item('b', false, 2), item('c', true, 2), item('d', false, 1), item('e', true, 1), item('f', true, 2)],
    '2026-12-01T09:20:00Z'),
  res('discover-ai.responsible-ai', false, false, [item('a', true, 1), item('b', true, 1)], '2026-12-01T09:40:00Z'),
  res('visual-intelligence.g4.l01-how-ai-sees', true, true,
    [item('mix-yellow', true, 3), item('mix-cyan', true, 2), item('q-pixel', true, 1), item('q-rgb', true, 1), item('q-detail', true, 2)],
    '2026-12-02T10:00:00Z'),
  res('ai-detective.underwater', true, true,
    [item('a', true, 1), item('b', true, 2), item('c', true, 1), item('d', true, 1), item('e', true, 3), item('f', true, 1), item('g', true, 1), item('h', false, 2)],
    '2026-12-03T10:00:00Z'),
  res('ai-detective.space', true, true,
    [item('a', true, 1), item('b', true, 1), item('c', true, 1), item('d', true, 2), item('e', true, 1), item('f', true, 1), item('g', true, 2), item('h', true, 1)],
    '2026-12-03T10:30:00Z'),
  res('prompt-lab.different-prompts', true, true,
    [item('a', true, 1), item('b', true, 2), item('c', true, 1), item('d', true, 1), item('e', true, 2), item('f', true, 1)],
    '2026-12-04T11:00:00Z'),
  res('prompt-lab.prompt-coach', true, true,
    [item('bedtime-write', true, 3, { scoreHistory: [1, 2, 4] }), item('science-write', true, 2, { scoreHistory: [3, 4] })],
    '2026-12-04T11:30:00Z'),
];

export const demoEstimates = {
  'DA-01': { mastery_probability: 0.86, independent_observations: 4 },
};
