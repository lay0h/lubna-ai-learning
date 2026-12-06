// Run: cd apps/web/src/features/ai-detective && node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  NO_EVIDENCE,
  VERDICTS,
  buildActivityResult,
  caseStatus,
  claimSolved,
  emptyProgress,
  evidenceItemId,
  expectedAnswer,
  gradeItem,
  isUnlocked,
  itemsOf,
  parseProgress,
  recordAttempt,
  resumeIndex,
  serializeProgress,
  verdictItemId,
} from './ai-detective.js';
import { content } from './content.v1.js';

const caseById = (id) => content.cases.find((c) => c.id === id);

function solveCase(progress, detectiveCase, correct = true) {
  for (const item of itemsOf(detectiveCase)) {
    const expected = expectedAnswer(detectiveCase, item);
    const wrong = item.type === 'verdict'
      ? VERDICTS.find((v) => v !== expected)
      : [...detectiveCase.evidence.map((e) => e.id), NO_EVIDENCE].find((v) => v !== expected);
    progress.items[item.id] = recordAttempt(progress.items[item.id], gradeItem(detectiveCase, item, correct ? expected : wrong));
  }
  return progress;
}

test('content: five cases matching the T03 world, the secret case requires the other four', () => {
  assert.deepEqual(content.cases.map((c) => c.id), ['underwater', 'space', 'animal-museum', 'science-lab', 'secret-case']);
  assert.deepEqual(caseById('secret-case').requires, ['underwater', 'space', 'animal-museum', 'science-lab']);
  assert.deepEqual(content.verdicts.map((v) => v.id), VERDICTS);
});

test('content: every scored judgment has an accessible source and a rationale', () => {
  const claimIds = new Set();
  for (const c of content.cases) {
    assert.ok(c.masteryThreshold > 0 && c.masteryThreshold <= itemsOf(c).length, `${c.id} threshold`);
    const cardIds = new Set(c.evidence.map((e) => e.id));
    assert.equal(cardIds.size, c.evidence.length, `${c.id} duplicate card ids`);
    assert.ok(!cardIds.has(NO_EVIDENCE));
    for (const e of c.evidence) {
      assert.ok(e.text.length > 10, `${e.id} text`);
      assert.ok(e.source.name, `${e.id} source name`);
      assert.match(e.source.url, /^https:\/\/[a-z0-9.-]+\.[a-z]{2,}\//i, `${e.id} source url`);
    }
    // Each case has one claim of each verdict, so guessing one verdict for all cannot pass.
    assert.deepEqual(c.claims.map((cl) => cl.verdict).sort(), [...VERDICTS].sort(), `${c.id} verdict mix`);
    for (const cl of c.claims) {
      assert.ok(!claimIds.has(cl.id), `duplicate claim ${cl.id}`);
      claimIds.add(cl.id);
      assert.ok(VERDICTS.includes(cl.verdict));
      assert.ok(cl.rationale.length > 10, `${cl.id} rationale`);
      if (cl.verdict === 'unsupported') assert.equal(cl.evidenceId, null, `${cl.id} unsupported has no card`);
      else assert.ok(cardIds.has(cl.evidenceId), `${cl.id} cites a card of its own case`);
    }
    // Every card is used: no decorative evidence without a scored judgment.
    for (const e of c.evidence) {
      if (c.id !== 'secret-case') assert.ok(c.claims.some((cl) => cl.evidenceId === e.id), `${e.id} unused`);
    }
  }
});

test('items: two per claim, and the expected answers come from the content', () => {
  const space = caseById('space');
  const items = itemsOf(space);
  assert.equal(items.length, 6);
  assert.equal(expectedAnswer(space, { type: 'verdict', claimId: 'moon-own-light' }), 'incorrect');
  assert.equal(expectedAnswer(space, { type: 'evidence', claimId: 'moon-own-light' }), 'moon-light');
  assert.equal(expectedAnswer(space, { type: 'evidence', claimId: 'moon-2040' }), NO_EVIDENCE);
  assert.throws(() => expectedAnswer(space, { type: 'verdict', claimId: 'nope' }));
});

test('rubric: correct, wrong, missing and foreign answers', () => {
  const sea = caseById('underwater');
  const v = { id: verdictItemId('whale-fish'), type: 'verdict', claimId: 'whale-fish' };
  const e = { id: evidenceItemId('whale-fish'), type: 'evidence', claimId: 'whale-fish' };
  assert.equal(gradeItem(sea, v, 'incorrect').correct, true);
  assert.equal(gradeItem(sea, v, 'supported').correct, false);
  assert.equal(gradeItem(sea, e, 'whale-mammal').correct, true);
  assert.equal(gradeItem(sea, e, 'octopus-body').correct, false);
  assert.equal(gradeItem(sea, e, NO_EVIDENCE).correct, false);
  assert.equal(gradeItem(sea, v, null).reason, 'no-answer');
  assert.equal(gradeItem(sea, v, 'maybe').reason, 'unknown-option');
  // A card from another case is not a valid answer here.
  assert.equal(gradeItem(sea, e, 'moon-light').reason, 'unknown-option');
});

test('ambiguous case: a half-true claim with an unsupported reason is "unsupported", with no deciding card', () => {
  const secret = caseById('secret-case');
  const v = { id: verdictItemId('bees-love-kids'), type: 'verdict', claimId: 'bees-love-kids' };
  const e = { id: evidenceItemId('bees-love-kids'), type: 'evidence', claimId: 'bees-love-kids' };
  assert.equal(gradeItem(secret, v, 'supported').correct, false);
  assert.equal(gradeItem(secret, v, 'unsupported').correct, true);
  // The honey card is related, but it does not decide the claim.
  assert.equal(gradeItem(secret, e, 'bees-honey').correct, false);
  assert.equal(gradeItem(secret, e, NO_EVIDENCE).correct, true);
});

test('rationale is shown only when verdict and evidence are both right', () => {
  const sea = caseById('underwater');
  const p = emptyProgress(content);
  const v = { id: verdictItemId('octopus-arms'), type: 'verdict', claimId: 'octopus-arms' };
  const e = { id: evidenceItemId('octopus-arms'), type: 'evidence', claimId: 'octopus-arms' };
  p.items[v.id] = recordAttempt(undefined, gradeItem(sea, v, 'supported'));
  assert.equal(claimSolved('octopus-arms', p), false);
  p.items[e.id] = recordAttempt(undefined, gradeItem(sea, e, 'whale-mammal'));
  assert.equal(claimSolved('octopus-arms', p), false);
  p.items[e.id] = recordAttempt(p.items[e.id], gradeItem(sea, e, 'octopus-body'));
  assert.equal(claimSolved('octopus-arms', p), true);
  assert.equal(p.items[e.id].attempts, 2);
});

test('the secret case unlocks only after the four cases are completed (not necessarily mastered)', () => {
  const p = emptyProgress(content);
  const secret = caseById('secret-case');
  assert.equal(isUnlocked(content, secret, p), false);
  for (const id of ['underwater', 'space', 'animal-museum']) solveCase(p, caseById(id));
  assert.equal(isUnlocked(content, secret, p), false);
  assert.equal(resumeIndex(content, p), 3);
  solveCase(p, caseById('science-lab'), false); // all wrong, but attempted
  assert.equal(caseStatus(caseById('science-lab'), p).meetsMastery, false);
  assert.equal(isUnlocked(content, secret, p), true);
  assert.equal(resumeIndex(content, p), 4);
  solveCase(p, secret);
  assert.equal(resumeIndex(content, p), null);
});

test('resume: round trip, and bad or outdated saved data starts fresh', () => {
  const p = solveCase(emptyProgress(content), caseById('underwater'));
  assert.deepEqual(parseProgress(serializeProgress(p), content).items, p.items);
  for (const raw of [null, '', 'x', '{}', JSON.stringify({ v: 9, items: {} })]) {
    assert.deepEqual(parseProgress(raw, content).items, {});
  }
  assert.deepEqual(parseProgress(JSON.stringify({ ...p, contentVersion: '0.0.1' }), content).items, {});
  const junk = { ...p, items: { ...p.items, 'ghost:verdict': { attempts: 1 } } };
  assert.ok(!('ghost:verdict' in parseProgress(JSON.stringify(junk), content).items));
});

test('activity result: per-case outcome with claim ids and cited sources', () => {
  const space = caseById('space');
  const p = solveCase(emptyProgress(content), space);
  const r = buildActivityResult(content, space, p, { now: new Date('2026-12-06T09:00:00Z'), eventId: 'e1' });
  assert.equal(r.activityId, 'ai-detective.space');
  assert.deepEqual(r.objectiveIds, ['AD-01']);
  assert.equal(r.rubricVersion, 'ad-case-1');
  assert.equal(r.completed, true);
  assert.deepEqual([r.outcome.score, r.outcome.maxScore, r.outcome.meetsMastery], [6, 6, true]);
  const moonEvidence = r.outcome.items.find((i) => i.itemId === 'moon-own-light:evidence');
  assert.equal(moonEvidence.evidenceSource, 'https://spaceplace.nasa.gov/all-about-the-moon/');
  assert.equal(r.outcome.items.find((i) => i.itemId === 'moon-2040:evidence').evidenceSource, undefined);
  assert.equal(r.recordedAt, '2026-12-06T09:00:00.000Z');
});
