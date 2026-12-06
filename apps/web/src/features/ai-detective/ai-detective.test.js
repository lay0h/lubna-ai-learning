// Run: cd apps/web/src/features/ai-detective && node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  NO_EVIDENCE,
  allCasesCompleted,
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
    assert.ok(c.asker && c.question, `${c.id} question`);
    const cardIds = new Set(c.evidence.map((e) => e.id));
    assert.equal(cardIds.size, c.evidence.length, `${c.id} duplicate card ids`);
    assert.ok(!cardIds.has(NO_EVIDENCE));
    for (const e of c.evidence) {
      assert.ok(e.title && e.text.length > 10, `${e.id} text`);
      assert.ok(e.source.name, `${e.id} source name`);
      assert.match(e.source.url, /^https:\/\/[a-z0-9.-]+\.[a-z]{2,}\//i, `${e.id} source url`);
    }
    for (const cl of c.claims) {
      assert.ok(!claimIds.has(cl.id), `duplicate claim ${cl.id}`);
      claimIds.add(cl.id);
      assert.ok(VERDICTS.includes(cl.verdict));
      assert.ok(cl.rationale.length > 10, `${cl.id} rationale`);
      if (cl.verdict === 'unsupported') assert.equal(cl.evidenceId, null, `${cl.id} unsupported has no card`);
      else assert.ok(cardIds.has(cl.evidenceId), `${cl.id} cites a card of its own case`);
    }
  }
});

// Strip tashkeel and punctuation so near-copies are caught.
const plain = (t) => t.replace(/[ً-ٰٟ«».،:!؟]/g, '').replace(/\s+/g, ' ').trim();

test('design: claims are paraphrased, never copied from a card', () => {
  for (const c of content.cases) {
    for (const cl of c.claims) {
      for (const e of c.evidence) {
        const a = plain(cl.text);
        const b = plain(e.text);
        assert.ok(!b.includes(a) && !a.includes(b), `${cl.id} copies card ${e.id}`);
      }
    }
  }
});

test('design: no answering by elimination or by always picking one verdict', () => {
  const profiles = new Set();
  for (const c of content.cases) {
    assert.ok(c.evidence.length >= 3, `${c.id} needs at least 3 cards`);
    assert.ok(c.claims.length >= 3, `${c.id} needs at least 3 claims`);
    const counts = Object.fromEntries(VERDICTS.map((v) => [v, c.claims.filter((cl) => cl.verdict === v).length]));
    assert.ok(Object.values(counts).filter((n) => n > 0).length >= 2, `${c.id} uses at least two verdicts`);
    // Always giving the same verdict never reaches mastery, even with every evidence answer right.
    for (const v of VERDICTS) assert.ok(counts[v] + c.claims.length < c.masteryThreshold, `${c.id}: always "${v}" must not pass`);
    profiles.add(VERDICTS.map((v) => counts[v]).join('-'));
  }
  assert.ok(profiles.size >= 2, 'cases must not all share the same verdict mix');
  // At least one related card that decides nothing, so evidence must be read, not guessed.
  const decoys = content.cases.flatMap((c) => c.evidence.filter((e) => !c.claims.some((cl) => cl.evidenceId === e.id)));
  assert.ok(decoys.length >= 1);
});

test('design: the secret case cites cards that do not say what the assistant claims', () => {
  const secret = caseById('secret-case');
  const cited = secret.claims.filter((cl) => secret.evidence.some((e) => cl.text.includes(`«${e.title}»`)));
  assert.ok(cited.length >= 2);
  for (const cl of cited) assert.notEqual(cl.verdict, 'supported', `${cl.id}: a misquoted source is not support`);
});

test('items: two per claim, and the expected answers come from the content', () => {
  const space = caseById('space');
  const items = itemsOf(space);
  assert.equal(items.length, 8);
  assert.equal(expectedAnswer(space, { type: 'verdict', claimId: 'moon-fire' }), 'incorrect');
  assert.equal(expectedAnswer(space, { type: 'evidence', claimId: 'moon-fire' }), 'moon');
  const sea = caseById('underwater');
  assert.equal(expectedAnswer(sea, { type: 'evidence', claimId: 'octopus-caves' }), NO_EVIDENCE);
  assert.throws(() => expectedAnswer(space, { type: 'verdict', claimId: 'nope' }));
});

test('rubric: correct, wrong, missing and foreign answers', () => {
  const sea = caseById('underwater');
  // Inference: the card never mentions surfacing, but lungs mean the whale must come up for air.
  const v = { id: verdictItemId('whale-never-surfaces'), type: 'verdict', claimId: 'whale-never-surfaces' };
  const e = { id: evidenceItemId('whale-never-surfaces'), type: 'evidence', claimId: 'whale-never-surfaces' };
  assert.equal(gradeItem(sea, v, 'incorrect').correct, true);
  assert.equal(gradeItem(sea, v, 'supported').correct, false);
  assert.equal(gradeItem(sea, e, 'whales').correct, true);
  assert.equal(gradeItem(sea, e, 'dolphins').correct, false); // related decoy card
  assert.equal(gradeItem(sea, e, NO_EVIDENCE).correct, false);
  assert.equal(gradeItem(sea, v, null).reason, 'no-answer');
  assert.equal(gradeItem(sea, v, 'maybe').reason, 'unknown-option');
  // A card from another case is not a valid answer here.
  assert.equal(gradeItem(sea, e, 'moon').reason, 'unknown-option');
});

test('ambiguous cases: true-but-unsupported, and a reason the cited card never gives', () => {
  // True in real life, but no card here talks about eggs: still "unsupported".
  const museum = caseById('animal-museum');
  const egg = { id: verdictItemId('ostrich-egg'), type: 'verdict', claimId: 'ostrich-egg' };
  assert.equal(gradeItem(museum, egg, 'supported').correct, false);
  assert.equal(gradeItem(museum, egg, 'unsupported').correct, true);
  // The assistant names the honey card, which is related but does not say bees love children.
  const secret = caseById('secret-case');
  const v = { id: verdictItemId('bees-love-kids-cited'), type: 'verdict', claimId: 'bees-love-kids-cited' };
  const e = { id: evidenceItemId('bees-love-kids-cited'), type: 'evidence', claimId: 'bees-love-kids-cited' };
  assert.equal(gradeItem(secret, v, 'supported').correct, false);
  assert.equal(gradeItem(secret, v, 'unsupported').correct, true);
  assert.equal(gradeItem(secret, e, 'honey-bees').correct, false);
  assert.equal(gradeItem(secret, e, NO_EVIDENCE).correct, true);
});

test('rationale is shown only when verdict and evidence are both right', () => {
  const sea = caseById('underwater');
  const p = emptyProgress(content);
  const v = { id: verdictItemId('octopus-gills'), type: 'verdict', claimId: 'octopus-gills' };
  const e = { id: evidenceItemId('octopus-gills'), type: 'evidence', claimId: 'octopus-gills' };
  p.items[v.id] = recordAttempt(undefined, gradeItem(sea, v, 'supported'));
  assert.equal(claimSolved('octopus-gills', p), false);
  p.items[e.id] = recordAttempt(undefined, gradeItem(sea, e, 'whales'));
  assert.equal(claimSolved('octopus-gills', p), false);
  p.items[e.id] = recordAttempt(p.items[e.id], gradeItem(sea, e, 'octopus'));
  assert.equal(claimSolved('octopus-gills', p), true);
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
  assert.equal(r.rubricVersion, 'ad-case-3');
  assert.equal(r.completed, true);
  assert.deepEqual([r.outcome.score, r.outcome.maxScore, r.outcome.meetsMastery], [8, 8, true]);
  const moonEvidence = r.outcome.items.find((i) => i.itemId === 'moon-fire:evidence');
  assert.equal(moonEvidence.evidenceSource, 'https://spaceplace.nasa.gov/all-about-the-moon/');
  const sea = caseById('underwater');
  const r2 = buildActivityResult(content, sea, solveCase(emptyProgress(content), sea));
  assert.equal(r2.outcome.items.find((i) => i.itemId === 'octopus-caves:evidence').evidenceSource, undefined);
  assert.equal(r2.outcome.maxScore, 8);
  assert.equal(r.recordedAt, '2026-12-06T09:00:00.000Z');
});

test('closing habit: three steps, a quick try, and it opens only when every case is completed', () => {
  const t = content.takeaway;
  assert.equal(t.steps.length, 3);
  assert.ok(t.practice.options.some((o) => o.id === t.practice.correctOptionId));
  assert.ok(t.practice.feedback.correct && t.practice.feedback.incorrect);
  const p = emptyProgress(content);
  assert.equal(allCasesCompleted(content, p), false);
  for (const c of content.cases.slice(0, 4)) solveCase(p, c);
  assert.equal(allCasesCompleted(content, p), false);
  solveCase(p, caseById('secret-case'), false); // completed, even if not mastered
  assert.equal(allCasesCompleted(content, p), true);
});
