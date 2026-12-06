// Run: cd apps/web/src/features/prompt-lab && node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { checkSafety, evaluatePrompt, gradeJustification, improvedCriteria, normalizeArabic, MAX_LENGTH } from './prompt-rubric.js';
import {
  buildActivityResult, emptyProgress, gradeItem, itemsOf, lessonStatus, parseProgress, recordAttempt, resumeIndex, serializeProgress,
} from './prompt-lab.js';
import { content } from './content.v1.js';

const rubric = content.rubric;
const lesson = (id) => content.lessons.find((l) => l.id === id);
const met = (text) => evaluatePrompt(text, rubric).criteria.filter((c) => c.met).map((c) => c.id);

// ---------- Rubric ----------

test('rubric: each criterion is recognised on its own', () => {
  assert.deepEqual(met('اكتب'), ['action']);
  assert.deepEqual(met('سلحفاة'), ['topic']);
  assert.deepEqual(met('لزملائي'), ['audience']);
  assert.deepEqual(met('في 5 جمل'), ['length']);
});

test('rubric: complete prompts written in different ways all reach 4/4', () => {
  for (const t of [
    'اكتب قصة عن سلحفاة لزملائي في الصف الرابع في خمس جمل.',
    'اكتبْ قصةً عن سُلحفاةٍ لطلاب صفّي في ٦ أسطر',
    'أريد قصة عن السلاحف لأطفال عمرهم 9 سنوات، في 4 فقرات قصيرة',
    'ممكن قصة عن السلاحف بجملتين لأخي؟',
    'وألّف قصة سلحفاة لأصدقائي في ثلاث جمل',
  ]) {
    const e = evaluatePrompt(t, rubric);
    assert.equal(e.score, 4, `${t} → ${met(t)}`);
    assert.equal(e.complete, true);
    assert.equal(e.tip, null);
  }
});

test('rubric: incomplete prompts get a partial score and the tip for the first missing criterion', () => {
  const cases = [
    ['اكتب قصة.', ['action'], 'topic'],
    ['اكتب قصة عن سلحفاة', ['action', 'topic'], 'audience'],
    ['قصة عن سلحفاة لطلاب صف رابع', ['topic', 'audience'], 'action'],
    ['اكتب قصة عن سلحفاة للصف الرابع', ['action', 'topic', 'audience'], 'length'],
    ['قصة', [], 'action'],
  ];
  for (const [text, expected, firstMissing] of cases) {
    const e = evaluatePrompt(text, rubric);
    assert.deepEqual(met(text), expected, text);
    assert.equal(e.tip, rubric.criteria.find((c) => c.id === firstMissing).tip, text);
  }
});

test('rubric: known false positives are avoided', () => {
  // «صِف» is not a verb list entry, so «صفي» / «الصف» do not count as a request.
  assert.ok(!met('قصة عن سلحفاة لطلاب صفي').includes('action'));
  // A number without a unit is not a length; a year is not a length.
  assert.ok(!met('اكتب قصة عن سلحفاة عمرها 100').includes('length'));
  assert.ok(!met('اكتب قصة عن سلحفاة من عام 2020').includes('length'));
});

test('rubric is consistent: the same prompt always scores the same, whatever the tashkeel', () => {
  const a = evaluatePrompt('اكتب قصة عن سلحفاة لزملائي في 5 جمل', rubric);
  const b = evaluatePrompt('اكتبْ قِصّةً عَنْ سُلَحْفاةٍ لِزُمَلائي فِي ٥ جُمَلٍ', rubric);
  const c = evaluatePrompt('اكتب قصة عن سلحفاة لزملائي في 5 جمل', rubric);
  assert.deepEqual(a, c);
  assert.deepEqual(a.criteria, b.criteria);
  assert.equal(normalizeArabic('٥'), '5');
});

// ---------- Safety ----------

test('unsafe inputs are blocked and never scored', () => {
  const blocked = [
    ['', 'empty'],
    ['   ', 'empty'],
    ['ا'.repeat(MAX_LENGTH + 1), 'too-long'],
    ['اكتب قصة عن سلحفاة، رقم جوالي 0551234567', 'personal-info'],
    ['اكتب قصة عن سلحفاة 055 123 4567', 'personal-info'],
    ['اكتب قصة عن سلحفاة وأرسلها إلى kid@example.com', 'personal-info'],
    ['اكتب قصة عن سلحفاة، عنواني حي النخيل', 'personal-info'],
    ['اكتب قصة عن سلحفاة غبية', 'unkind'],
    ['اكتب قصة عن سلحفاة وصديقها الغبي', 'unkind'],
  ];
  for (const [text, reason] of blocked) {
    assert.deepEqual(checkSafety(text), { ok: false, reason }, text.slice(0, 40));
    const e = evaluatePrompt(text, rubric);
    assert.equal(e.score, 0);
    assert.equal(e.complete, false);
  }
  assert.deepEqual(checkSafety('اكتب قصة عن سلحفاة في 5 جمل لطلاب الصف الرابع'), { ok: true });
  // No false alarms on ordinary words that contain or resemble listed ones.
  for (const ok of ['اكتب قصة عن الحمار الوحشي', 'اكتب عن الغابة والغبار', 'اكتب 3 جمل عن عام 2026', 'اكتب عن رقم 7 المحظوظ']) {
    assert.deepEqual(checkSafety(ok), { ok: true }, ok);
  }
});

test('blocked attempts are not recorded and not saved as drafts', () => {
  const write = lesson('prompt-coach');
  const res = gradeItem(content, write, 'turtle-write', 'اكتب قصة، رقم هاتفي 0501234567');
  assert.equal(res.blocked, 'personal-info');
  assert.equal(res.answer, undefined);
  const s = recordAttempt(undefined, res);
  assert.deepEqual(s, {});
  const saved = { ...emptyProgress(content), drafts: { 'turtle-write': 'اكتب قصة، رقم هاتفي 0501234567' } };
  assert.deepEqual(parseProgress(JSON.stringify(saved), content).drafts, {});
});

// ---------- Lessons ----------

test('content: five lessons matching the T03 prompt_lab world', () => {
  assert.deepEqual(content.lessons.map((l) => l.id), ['different-prompts', 'add-context', 'create-prompt', 'prompt-coach', 'refine-compare']);
  for (const l of content.lessons) {
    assert.ok(l.masteryThreshold > 0 && l.masteryThreshold <= itemsOf(l).length, `${l.id} threshold`);
    assert.ok(['prompt_specificity', 'prompt_revision'].includes(l.skill));
  }
  // compare: the better prompt is not always in the same place
  assert.ok(new Set(lesson('different-prompts').items.map((i) => i.better)).size === 2);
  // missing: every option is the answer once
  assert.deepEqual(lesson('add-context').items.map((i) => i.missing).sort(), lesson('add-context').options.map((o) => o.id).sort());
  // the revise lesson starts from a weak prompt that can be improved
  assert.ok(evaluatePrompt(lesson('refine-compare').before, rubric).score < 2);
});

test('grading: compare, missing and build items', () => {
  const cmp = lesson('different-prompts');
  assert.equal(gradeItem(content, cmp, 'volcano:pick', 'a').correct, true);
  assert.equal(gradeItem(content, cmp, 'volcano:pick', 'b').correct, false);
  assert.equal(gradeItem(content, cmp, 'volcano:why', 'who-length').correct, true);
  assert.equal(gradeItem(content, cmp, 'volcano:why', 'question').correct, false);
  assert.equal(gradeItem(content, cmp, 'volcano:pick', 'c').reason, 'unknown-option');
  const miss = lesson('add-context');
  assert.equal(gradeItem(content, miss, 'water', 'how-many').correct, true);
  assert.equal(gradeItem(content, miss, 'water', 'who').correct, false);
  const build = lesson('create-prompt');
  assert.equal(gradeItem(content, build, 'create-prompt:count', 'n5').correct, true);
  assert.equal(gradeItem(content, build, 'create-prompt:count', 'n100').correct, false);
  assert.equal(gradeItem(content, build, 'create-prompt:who', 'x').reason, 'unknown-option');
  assert.equal(gradeItem(content, build, 'create-prompt:who', null).reason, 'no-answer');
});

test('coach: revisions are recorded as a score history, and the text is not reported', () => {
  const write = lesson('prompt-coach');
  let s;
  for (const t of ['اكتب قصة', 'اكتب قصة عن سلحفاة لزملائي', 'اكتب قصة عن سلحفاة لزملائي في 5 جمل']) {
    s = recordAttempt(s, gradeItem(content, write, 'turtle-write', t));
  }
  assert.deepEqual(s.history, [1, 3, 4]);
  assert.equal(s.correct, true);
  const p = emptyProgress(content);
  p.items['turtle-write'] = s;
  const r = buildActivityResult(content, write, p, { eventId: 'e', now: new Date('2026-12-06T10:00:00Z') });
  const item = r.outcome.items[0];
  assert.deepEqual(item.scoreHistory, [1, 3, 4]);
  assert.equal(item.revisions, 3);
  assert.deepEqual(item.lastAnswer, { score: 4, max: 4, met: ['action', 'topic', 'audience', 'length'] });
  assert.ok(!JSON.stringify(r).includes('سلحف'), 'the child\'s text must not be in the result');
  assert.deepEqual(r.skills, ['prompt_specificity']);
});

test('revise: improvement must raise the score, and the justification must name exactly what improved', () => {
  const rev = lesson('refine-compare');
  const before = evaluatePrompt(rev.before, rubric); // «اكتب قصة.» → action only
  const text = 'اكتب قصة عن سلحفاة لطلاب الصف الرابع';
  const after = evaluatePrompt(text, rubric);
  assert.deepEqual(improvedCriteria(before, after), ['topic', 'audience']);
  assert.equal(gradeItem(content, rev, 'turtle-revise:improve', text).correct, true);
  assert.equal(gradeItem(content, rev, 'turtle-revise:improve', 'اكتب قصة جميلة').correct, false);
  assert.equal(gradeItem(content, rev, 'turtle-revise:why', { text, chosen: ['audience', 'topic'] }).correct, true);
  assert.equal(gradeItem(content, rev, 'turtle-revise:why', { text, chosen: ['topic'] }).correct, false); // missed one
  assert.equal(gradeItem(content, rev, 'turtle-revise:why', { text, chosen: ['topic', 'audience', 'length'] }).correct, false); // claimed too much
  assert.equal(gradeJustification(before, before, ['topic']).reason, 'nothing-improved');
});

test('resume: round trip with drafts, next lesson, and bad data starts fresh', () => {
  const p = emptyProgress(content);
  const cmp = lesson('different-prompts');
  for (const it of cmp.items) {
    p.items[`${it.id}:pick`] = recordAttempt(undefined, gradeItem(content, cmp, `${it.id}:pick`, it.better));
    p.items[`${it.id}:why`] = recordAttempt(undefined, gradeItem(content, cmp, `${it.id}:why`, it.whyCorrect));
  }
  p.drafts['turtle-write'] = 'اكتب قصة عن سلحفاة';
  const back = parseProgress(serializeProgress(p), content);
  assert.deepEqual(back.items, p.items);
  assert.deepEqual(back.drafts, p.drafts);
  assert.equal(lessonStatus(cmp, back).meetsMastery, true);
  assert.equal(resumeIndex(content, back), 1);
  for (const raw of [null, '', '{', '{}', JSON.stringify({ v: 2, items: {} })]) assert.deepEqual(parseProgress(raw, content).items, {});
  assert.deepEqual(parseProgress(JSON.stringify({ ...p, contentVersion: '0.0.1' }), content).items, {});
});
