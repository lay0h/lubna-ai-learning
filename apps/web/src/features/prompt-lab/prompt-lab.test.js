// Run: cd apps/web/src/features/prompt-lab && node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  checkSafety, evaluatePrompt, gradeJustification, improvedCriteria, normalizeArabic, requestedLength, simulateReply, MAX_LENGTH,
} from './prompt-rubric.js';
import {
  buildActivityResult, emptyProgress, gradeItem, itemsOf, lessonStatus, parseProgress, recordAttempt, resumeIndex, serializeProgress,
} from './prompt-lab.js';
import { content } from './content.v1.js';

const { rubric, tasks } = content;
const lesson = (id) => content.lessons.find((l) => l.id === id);
const ev = (text, task = tasks.bedtime) => evaluatePrompt(text, task, rubric);
const states = (text, task) => Object.fromEntries(ev(text, task).criteria.map((c) => [c.id, c.state]));

// ---------- Rubric: fit to the goal ----------

test('rubric: complete prompts written in different ways reach 4/4 for their own task', () => {
  const cases = [
    ['اكتب قصة عن سلحفاة لأختي الصغيرة في 5 جمل.', tasks.bedtime],
    ['ممكن قصة عن السلاحف بجملتين لطفلة عمرها 6 سنوات؟', tasks.bedtime],
    ['اكتبْ قصةً عن سُلحفاةٍ لأختي في ٤ أسطر', tasks.bedtime],
    ['اقترح 3 أفكار لمشروع علوم لطلاب الصف الرابع', tasks.science],
    ['أريد ثلاث تجارب علمية سهلة لزملائي في صفي', tasks.science],
    ['اشرح المطر لأخي في الصف الأول في 3 جمل', tasks.rain],
  ];
  for (const [text, task] of cases) assert.equal(ev(text, task).score, 4, `${text} → ${JSON.stringify(states(text, task))}`);
});

test('rubric: a criterion that is present but wrong for the goal is a mismatch, with its own tip', () => {
  assert.deepEqual(states('اكتب قصة عن سلحفاة لطلاب الجامعة في 5 جمل'), { action: 'met', topic: 'met', audience: 'mismatch', length: 'met' });
  assert.equal(ev('اكتب قصة عن سلحفاة لطلاب الجامعة في 5 جمل').tip, tasks.bedtime.mismatchTips.audience);
  assert.deepEqual(states('اكتب قصة عن سلحفاة لأختي في 100 جملة'), { action: 'met', topic: 'met', audience: 'met', length: 'mismatch' });
  assert.equal(ev('اكتب قصة عن سلحفاة لأختي في 100 جملة').tip, tasks.bedtime.mismatchTips.length);
  // The same words fit one goal and not another.
  assert.equal(states('اقترح 3 أفكار لمشروع علوم لطلاب الصف الرابع', tasks.science).audience, 'met');
  assert.equal(states('اشرح المطر لطلاب الصف الرابع في 3 جمل', tasks.rain).audience, 'missing');
});

test('rubric: incomplete prompts get the task\'s tip for the first missing criterion', () => {
  const cases = [
    ['قصة', 'action'],
    ['اكتب قصة.', 'topic'],
    ['اكتب قصة عن سلحفاة', 'audience'],
    ['اكتب قصة عن سلحفاة لأختي', 'length'],
  ];
  for (const [text, missing] of cases) assert.equal(ev(text).tip, tasks.bedtime.tips[missing], text);
});

test('rubric: requested length is read from digits, number words and duals', () => {
  assert.equal(requestedLength('في 5 جمل'), 5);
  assert.equal(requestedLength('في ٦ أسطر'), 6);
  assert.equal(requestedLength('ثلاث نقاط'), 3);
  assert.equal(requestedLength('بجملتين'), 2);
  assert.equal(requestedLength('3 أفكار'), 3);
  assert.equal(requestedLength('عمرها 100'), null); // a number without a unit is not a length
  assert.equal(requestedLength('من عام 2020'), null);
});

test('rubric: known false positives are avoided', () => {
  assert.equal(states('قصة عن سلحفاة لطلاب صفي', tasks.science).action, 'missing'); // «صفي» is not «صِف»
  assert.equal(states('قصة عن سلحفاة لأختي').action, 'missing');
});

test('rubric is consistent: the same prompt always scores the same, whatever the tashkeel', () => {
  const a = ev('اكتب قصة عن سلحفاة لأختي في 5 جمل');
  const b = ev('اكتبْ قِصّةً عَنْ سُلَحْفاةٍ لِأُخْتي فِي ٥ جُمَلٍ');
  assert.deepEqual(a, ev('اكتب قصة عن سلحفاة لأختي في 5 جمل'));
  assert.deepEqual(a.criteria, b.criteria);
  assert.equal(normalizeArabic('٥'), '5');
});

// ---------- Simulated assistant ----------

test('simulated reply shows the effect of each missing piece', () => {
  const t = tasks.bedtime;
  const reply = (text) => simulateReply(t, ev(text));
  assert.equal(reply('قصة عن سلحفاة').kind, 'clarify'); // no request
  const off = reply('اكتب قصة لأختي في 3 جمل'); // no topic
  assert.equal(off.onTopic, false);
  assert.deepEqual(off.lines, t.replies.offSimple.slice(0, 3));
  const hard = reply('اكتب قصة عن سلحفاة لطلاب الجامعة في 3 جمل'); // wrong audience
  assert.deepEqual(hard.lines, t.replies.onHard.slice(0, 3));
  const long = reply('اكتب قصة عن سلحفاة لأختي'); // no length
  assert.equal(long.overflow, true);
  assert.equal(long.lines.at(-1), t.replies.tail);
  const good = reply('اكتب قصة عن سلحفاة لأختي في 4 جمل');
  assert.deepEqual(good, { kind: 'answer', lines: t.replies.onSimple.slice(0, 4), overflow: false, onTopic: true, simple: true });
  assert.equal(simulateReply(t, ev('اكتب قصة، رقم جوالي 0551234567')), null); // blocked text gets no reply
});

test('content: every task has replies for every case, and lengths fit the reply pools', () => {
  for (const t of Object.values(tasks)) {
    for (const k of ['onSimple', 'onHard', 'offSimple', 'offHard']) {
      assert.ok(t.replies[k].length >= t.length.max, `${t.id}.${k} needs at least ${t.length.max} lines`);
    }
    assert.ok(t.replies.clarify && t.replies.tail);
    for (const c of rubric.criteria) assert.ok(t.tips[c.id], `${t.id} tip ${c.id}`);
    assert.ok(t.mismatchTips.audience && t.mismatchTips.length);
    assert.ok(!t.audience.fit.some((k) => t.audience.mismatch.includes(k)), t.id);
  }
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
    assert.equal(ev(text).score, 0);
  }
  for (const ok of ['اكتب قصة عن الحمار الوحشي', 'اكتب عن الغابة والغبار', 'اكتب 3 جمل عن عام 2026', 'اكتب عن رقم 7 المحظوظ']) {
    assert.deepEqual(checkSafety(ok), { ok: true }, ok);
  }
});

test('blocked attempts are not recorded and not saved as drafts', () => {
  const write = lesson('prompt-coach');
  const res = gradeItem(content, write, 'bedtime-write', 'اكتب قصة، رقم هاتفي 0501234567');
  assert.equal(res.blocked, 'personal-info');
  assert.deepEqual(recordAttempt(undefined, res), {});
  const saved = { ...emptyProgress(content), drafts: { 'bedtime-write': 'اكتب قصة، رقم هاتفي 0501234567' } };
  assert.deepEqual(parseProgress(JSON.stringify(saved), content).drafts, {});
});

// ---------- Lessons ----------

test('content: five lessons matching the T03 prompt_lab world', () => {
  assert.deepEqual(content.lessons.map((l) => l.id), ['different-prompts', 'add-context', 'create-prompt', 'prompt-coach', 'refine-compare']);
  for (const l of content.lessons) {
    assert.ok(l.masteryThreshold > 0 && l.masteryThreshold <= itemsOf(l).length, `${l.id} threshold`);
    assert.ok(['prompt_specificity', 'prompt_revision'].includes(l.skill));
  }
  assert.equal(new Set(lesson('different-prompts').items.map((i) => i.better)).size, 2);
  assert.deepEqual(lesson('add-context').items.map((i) => i.missing).sort(), lesson('add-context').options.map((o) => o.id).sort());
  // The coach uses different tasks, so the skill is practised, not one sentence memorised.
  assert.ok(new Set(lesson('prompt-coach').items.map((i) => i.task)).size >= 2);
  // The friend's prompt can be improved, and its reply shows the problems.
  const rev = lesson('refine-compare');
  const before = evaluatePrompt(rev.before, tasks[rev.task], rubric);
  assert.ok(before.score <= 2);
  assert.equal(simulateReply(tasks[rev.task], before).overflow, true);
});

test('grading: compare, missing and build items', () => {
  const cmp = lesson('different-prompts');
  assert.equal(gradeItem(content, cmp, 'volcano:pick', 'a').correct, true);
  assert.equal(gradeItem(content, cmp, 'volcano:pick', 'b').correct, false);
  assert.equal(gradeItem(content, cmp, 'volcano:why', 'who-length').correct, true);
  assert.equal(gradeItem(content, cmp, 'volcano:pick', 'c').reason, 'unknown-option');
  const miss = lesson('add-context');
  assert.equal(gradeItem(content, miss, 'water', 'how-many').correct, true);
  assert.equal(gradeItem(content, miss, 'water', 'who').correct, false);
  const build = lesson('create-prompt');
  assert.equal(gradeItem(content, build, 'create-prompt:count', 'n5').correct, true);
  assert.equal(gradeItem(content, build, 'create-prompt:count', 'n100').correct, false);
  assert.equal(gradeItem(content, build, 'create-prompt:who', null).reason, 'no-answer');
});

test('coach: revisions are recorded per task as a score history, and the text is not reported', () => {
  const write = lesson('prompt-coach');
  let s;
  for (const t of ['اكتب قصة', 'اكتب قصة عن سلحفاة لطلاب الجامعة', 'اكتب قصة عن سلحفاة لأختي في 5 جمل']) {
    s = recordAttempt(s, gradeItem(content, write, 'bedtime-write', t));
  }
  assert.deepEqual(s.history, [1, 2, 4]);
  assert.equal(s.correct, true);
  const p = emptyProgress(content);
  p.items['bedtime-write'] = s;
  const r = buildActivityResult(content, write, p, { eventId: 'e', now: new Date('2026-12-06T10:00:00Z') });
  const item = r.outcome.items.find((i) => i.itemId === 'bedtime-write');
  assert.deepEqual(item.scoreHistory, [1, 2, 4]);
  assert.equal(item.revisions, 3);
  assert.deepEqual(item.lastAnswer, { score: 4, max: 4, met: ['action', 'topic', 'audience', 'length'], mismatch: [] });
  assert.equal(r.completed, false); // the science task is not attempted yet
  assert.ok(!JSON.stringify(r).includes('سلحف'), 'the child\'s text must not be in the result');
});

test('revise: improvement must raise the score, and the justification must name exactly what improved', () => {
  const rev = lesson('refine-compare');
  const task = tasks[rev.task];
  const before = evaluatePrompt(rev.before, task, rubric); // «اشرح المطر.» → action + topic
  const text = 'اشرح المطر لأخي في الصف الأول في 3 جمل';
  const after = evaluatePrompt(text, task, rubric);
  assert.deepEqual(improvedCriteria(before, after), ['audience', 'length']);
  assert.equal(gradeItem(content, rev, 'rain-revise:improve', text).correct, true);
  assert.equal(gradeItem(content, rev, 'rain-revise:improve', 'اشرح المطر لطلاب الجامعة').correct, false);
  assert.equal(gradeItem(content, rev, 'rain-revise:why', { text, chosen: ['length', 'audience'] }).correct, true);
  assert.equal(gradeItem(content, rev, 'rain-revise:why', { text, chosen: ['audience'] }).correct, false);
  assert.equal(gradeItem(content, rev, 'rain-revise:why', { text, chosen: ['audience', 'length', 'topic'] }).correct, false);
  assert.equal(gradeJustification(before, before, ['topic']).reason, 'nothing-improved');
});

test('resume: round trip with drafts, next lesson, and bad data starts fresh', () => {
  const p = emptyProgress(content);
  const cmp = lesson('different-prompts');
  for (const it of cmp.items) {
    p.items[`${it.id}:pick`] = recordAttempt(undefined, gradeItem(content, cmp, `${it.id}:pick`, it.better));
    p.items[`${it.id}:why`] = recordAttempt(undefined, gradeItem(content, cmp, `${it.id}:why`, it.whyCorrect));
  }
  p.drafts['bedtime-write'] = 'اكتب قصة عن سلحفاة';
  const back = parseProgress(serializeProgress(p), content);
  assert.deepEqual(back.items, p.items);
  assert.deepEqual(back.drafts, p.drafts);
  assert.equal(lessonStatus(cmp, back).meetsMastery, true);
  assert.equal(resumeIndex(content, back), 1);
  for (const raw of [null, '', '{', '{}', JSON.stringify({ v: 2, items: {} })]) assert.deepEqual(parseProgress(raw, content).items, {});
  assert.deepEqual(parseProgress(JSON.stringify({ ...p, contentVersion: '0.0.1' }), content).items, {});
});
