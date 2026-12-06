// T11 — AI Detective & Evidence: pure logic (no DOM).
// Each claim gives two scored items: the verdict (supported / incorrect / unsupported)
// and the evidence (which card decides it, or "none" for an unsupported claim).

export const VERDICTS = ['supported', 'incorrect', 'unsupported'];
export const NO_EVIDENCE = 'none';

export const verdictItemId = (claimId) => `${claimId}:verdict`;
export const evidenceItemId = (claimId) => `${claimId}:evidence`;

/** The scored items of one case, in order. */
export function itemsOf(detectiveCase) {
  return detectiveCase.claims.flatMap((c) => [
    { id: verdictItemId(c.id), type: 'verdict', claimId: c.id },
    { id: evidenceItemId(c.id), type: 'evidence', claimId: c.id },
  ]);
}

/** The answer the rubric expects for an item. */
export function expectedAnswer(detectiveCase, item) {
  const claim = detectiveCase.claims.find((c) => c.id === item.claimId);
  if (!claim) throw new Error(`Unknown claim ${item.claimId}`);
  return item.type === 'verdict' ? claim.verdict : (claim.evidenceId ?? NO_EVIDENCE);
}

export function gradeItem(detectiveCase, item, answer) {
  if (answer == null) return { correct: false, reason: 'no-answer' };
  const allowed = item.type === 'verdict'
    ? VERDICTS
    : [...detectiveCase.evidence.map((e) => e.id), NO_EVIDENCE];
  if (!allowed.includes(answer)) return { correct: false, reason: 'unknown-option' };
  return { correct: answer === expectedAnswer(detectiveCase, item), answer };
}

/** Record one attempt. A correct answer stays correct after later retries. */
export function recordAttempt(state = {}, result) {
  return {
    attempts: (state.attempts ?? 0) + 1,
    correct: Boolean(state.correct) || Boolean(result.correct),
    lastAnswer: result.answer ?? null,
  };
}

/** True when both the verdict and the evidence of a claim are correct: the rationale can be shown. */
export function claimSolved(claimId, progress) {
  return Boolean(progress.items[verdictItemId(claimId)]?.correct && progress.items[evidenceItemId(claimId)]?.correct);
}

// ---------- Progress (resume) ----------

export const PROGRESS_VERSION = 1;

export function emptyProgress(content) {
  return { v: PROGRESS_VERSION, contentVersion: content.version, items: {} };
}

export function parseProgress(raw, content) {
  if (!raw) return emptyProgress(content);
  try {
    const p = JSON.parse(raw);
    if (p?.v !== PROGRESS_VERSION || p.contentVersion !== content.version || typeof p.items !== 'object' || !p.items) {
      return emptyProgress(content);
    }
    const known = new Set(content.cases.flatMap((c) => itemsOf(c).map((i) => i.id)));
    const items = {};
    for (const [id, s] of Object.entries(p.items)) {
      if (known.has(id) && Number.isInteger(s?.attempts) && s.attempts >= 0) {
        items[id] = { attempts: s.attempts, correct: Boolean(s.correct), lastAnswer: s.lastAnswer ?? null };
      }
    }
    return { v: PROGRESS_VERSION, contentVersion: content.version, items };
  } catch {
    return emptyProgress(content);
  }
}

export const serializeProgress = (progress) => JSON.stringify(progress);

export function caseStatus(detectiveCase, progress) {
  const items = itemsOf(detectiveCase);
  const states = items.map((i) => progress.items[i.id] ?? {});
  const answered = states.filter((s) => (s.attempts ?? 0) > 0).length;
  const correct = states.filter((s) => s.correct).length;
  return {
    answered,
    total: items.length,
    correct,
    completed: answered === items.length,
    meetsMastery: correct >= detectiveCase.masteryThreshold,
  };
}

/** A case is open when every case it requires is completed. */
export function isUnlocked(content, detectiveCase, progress) {
  return (detectiveCase.requires ?? []).every((id) => {
    const req = content.cases.find((c) => c.id === id);
    return req && caseStatus(req, progress).completed;
  });
}

/** True when every case is completed: the closing habit screen opens. */
export function allCasesCompleted(content, progress) {
  return content.cases.every((c) => caseStatus(c, progress).completed);
}

/** First open case that is not completed, or null. */
export function resumeIndex(content, progress) {
  const i = content.cases.findIndex((c) => isUnlocked(content, c, progress) && !caseStatus(c, progress).completed);
  return i === -1 ? null : i;
}

// ---------- Activity result ----------

function newEventId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return 'evt-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);
}

/**
 * One result per case, in the proposed docs/API_CONTRACTS.md shape (same as T02, T06, T09).
 * Each item carries its claim and the cited source so T13 can see which evidence was used.
 */
export function buildActivityResult(content, detectiveCase, progress, { now = new Date(), eventId = newEventId() } = {}) {
  const items = itemsOf(detectiveCase).map((item) => {
    const s = progress.items[item.id] ?? {};
    const expected = expectedAnswer(detectiveCase, item);
    const card = item.type === 'evidence' ? detectiveCase.evidence.find((e) => e.id === expected) : null;
    return {
      itemId: item.id,
      itemType: item.type,
      claimId: item.claimId,
      objectiveId: detectiveCase.objectiveId,
      correct: Boolean(s.correct),
      attempts: s.attempts ?? 0,
      hintsUsed: 0,
      lastAnswer: s.lastAnswer ?? null,
      ...(card ? { evidenceSource: card.source.url } : {}),
    };
  });
  const status = caseStatus(detectiveCase, progress);
  return {
    eventId,
    activityId: detectiveCase.activityId,
    contentVersion: content.version,
    rubricVersion: detectiveCase.rubricVersion,
    objectiveIds: [detectiveCase.objectiveId],
    attempts: items.reduce((s, i) => s + i.attempts, 0),
    hintsUsed: 0,
    completed: status.completed,
    outcome: { score: status.correct, maxScore: status.total, meetsMastery: status.meetsMastery, items },
    recordedAt: now.toISOString(),
  };
}
