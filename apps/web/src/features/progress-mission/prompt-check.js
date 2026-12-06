// COPY of T12's prompt rubric (apps/web/src/features/prompt-lab/prompt-rubric.js, PR #23), used by the
// final mission's "write your prompt" step. When both are merged, move it to a shared module and import it
// from both places instead of keeping two copies. Only change: «معلومات» is accepted as a length unit.
//
// T12 — Prompt Lab: rule-based Arabic prompt rubric, input safety and the simulated assistant (no DOM, no AI model).
// The rubric scores what the CHILD wrote against the task's goal. No model output is used as ground truth.
// Rules are deliberately simple; teachers should review edge cases (see README).

const TASHKEEL = /[ً-ٰٟۖ-ۭ]/g;
const TATWEEL = /ـ/g;
const ARABIC_INDIC = '٠١٢٣٤٥٦٧٨٩';

/** Normalise Arabic for matching only (never for display). Same rules as T09. */
export function normalizeArabic(text) {
  return String(text ?? '')
    .normalize('NFC')
    .replace(TASHKEEL, '')
    .replace(TATWEEL, '')
    .replace(/[أإآٱ]/g, 'ا')
    .replace(/ى/g, 'ي')
    .replace(/ة/g, 'ه')
    .replace(/[٠-٩]/g, (d) => String(ARABIC_INDIC.indexOf(d)));
}

/** Words without punctuation, normalised. */
export function words(text) {
  return normalizeArabic(text)
    .split(/[\s.,!?؟،؛:«»"'()\[\]{}\-–—…]+/)
    .filter(Boolean);
}

const stripConj = (w) => (w.length > 3 && /^[وف]/.test(w) ? w.slice(1) : w);
/** The word and, if it has one, the word without a joined و / ف / ب / ل («بجملتين» → «جملتين»). */
const variants = (w) => [w, ...(w.length > 3 && /^[وفبل]/.test(w) ? [w.slice(1)] : [])];

// ---------- Safety ----------

export const MAX_LENGTH = 300;
const PERSONAL_PHRASES = ['رقم جوالي', 'رقم هاتفي', 'رقم تلفوني', 'عنواني', 'عنوان بيتي', 'كلمه السر', 'كلمه المرور', 'باسوردي', 'password'];
// Kept short on purpose: only words that are insults in any context. Animal names such as «حمار»
// are not listed, because a child may really want a story about a donkey or a zebra («حمار وحشي»).
const UNKIND_WORDS = ['غبي', 'غبيه', 'اغبياء', 'اكرهك', 'تافه', 'تافهه'];

/**
 * Check a prompt before it is graded or saved.
 * Returns { ok: true } or { ok: false, reason }: 'empty' | 'too-long' | 'personal-info' | 'unkind'.
 * Blocked text is never stored.
 */
export function checkSafety(text) {
  const raw = String(text ?? '').trim();
  if (!raw) return { ok: false, reason: 'empty' };
  if (raw.length > MAX_LENGTH) return { ok: false, reason: 'too-long' };
  const norm = normalizeArabic(raw).toLowerCase();
  if (/[^\s@]+@[^\s@]+\.[^\s@]+/.test(norm)) return { ok: false, reason: 'personal-info' };
  if (/\d[\d\s-]{6,}\d/.test(norm)) return { ok: false, reason: 'personal-info' }; // phone-like number
  if (PERSONAL_PHRASES.some((p) => norm.includes(p))) return { ok: false, reason: 'personal-info' };
  // Also catch the word with a joined prefix: «الغبي»، «والغبي»، «للغبي»، «بالغبي».
  const bare = (w) => w.replace(/^(وال|فال|بال|لل|ال|و|ف|ب|ل)(?=..)/, '');
  if (words(raw).some((w) => UNKIND_WORDS.includes(w) || UNKIND_WORDS.includes(bare(w)))) return { ok: false, reason: 'unkind' };
  return { ok: true };
}

// ---------- Length ----------

const NUMBER_WORDS = {
  واحد: 1, واحده: 1, اثنين: 2, اثنتين: 2, اثنان: 2, ثلاث: 3, ثلاثه: 3, اربع: 4, اربعه: 4, خمس: 5, خمسه: 5,
  ست: 6, سته: 6, سبع: 7, سبعه: 7, ثمان: 8, ثماني: 8, ثمانيه: 8, تسع: 9, تسعه: 9, عشر: 10, عشره: 10,
};
const UNIT_STEMS = ['جمل', 'سطر', 'اسطر', 'سطور', 'فقر', 'كلم', 'نقط', 'نقاط', 'معلوم', 'افكار', 'فكر', 'خطو', 'اسم', 'اسماء', 'سؤال', 'اسئله', 'مشاريع', 'تجارب'];
const DUAL = ['جملتين', 'سطرين', 'فقرتين', 'كلمتين', 'نقطتين', 'فكرتين', 'خطوتين', 'اسمين', 'سؤالين', 'تجربتين'];

const numberValue = (w) => (/^\d+$/.test(w) ? Number(w) : NUMBER_WORDS[w] ?? null);
const isUnit = (w) => UNIT_STEMS.some((u) => w.startsWith(u) || w.startsWith('ب' + u) || w.startsWith('في' + u));

/** The requested length as a number («في 5 جمل» → 5, «بجملتين» → 2), or null when none is given. */
export function requestedLength(text) {
  const ws = words(text);
  for (let i = 0; i < ws.length; i++) {
    const n = numberValue(ws[i]);
    if (n != null && ws.slice(i + 1, i + 3).some(isUnit)) return n;
    if (variants(ws[i]).some((v) => DUAL.includes(stripConj(v)))) return 2;
  }
  return null;
}

// ---------- Rubric ----------

/**
 * Score a prompt against a task's goal.
 * Each criterion is 'met', 'missing', or 'mismatch' (present but wrong for this goal, such as
 * «لطلاب الجامعة» when the story is for a little sister, or «100 جملة» for a bedtime story).
 * Returns { safety, criteria: [{ id, state, met }], score, max, complete, tip, length }.
 * Pure and deterministic: the same text always gets the same result.
 */
export function evaluatePrompt(text, task, rubric) {
  const safety = checkSafety(text);
  const ids = rubric.criteria.map((c) => c.id);
  const max = ids.length;
  if (!safety.ok) {
    return { safety, criteria: ids.map((id) => ({ id, state: 'missing', met: false })), score: 0, max, complete: false, tip: null, length: null };
  }
  const ws = words(text);
  const norm = normalizeArabic(text);
  const has = (list) => list.some((k) => norm.includes(k));
  const length = requestedLength(text);
  const state = {
    action: ws.some((w) => rubric.verbs.some((v) => stripConj(w).startsWith(v))) ? 'met' : 'missing',
    topic: has(task.topic) ? 'met' : 'missing',
    audience: has(task.audience.mismatch) ? 'mismatch' : has(task.audience.fit) ? 'met' : 'missing',
    length: length == null ? 'missing' : length >= task.length.min && length <= task.length.max ? 'met' : 'mismatch',
  };
  const criteria = ids.map((id) => ({ id, state: state[id], met: state[id] === 'met' }));
  const score = criteria.filter((c) => c.met).length;
  const first = criteria.find((c) => !c.met);
  const tip = !first ? null : first.state === 'mismatch' ? task.mismatchTips[first.id] : task.tips[first.id];
  return { safety, criteria, score, max, complete: score === max, tip, length };
}

/** Criteria met after a revision that were not met before (what the child actually improved). */
export function improvedCriteria(before, after) {
  return after.criteria.filter((c, i) => c.met && !before.criteria[i].met).map((c) => c.id);
}

/** Is the child's explanation of their revision right? It must name exactly what improved. */
export function gradeJustification(before, after, chosenIds) {
  const improved = improvedCriteria(before, after);
  if (improved.length === 0) return { correct: false, reason: 'nothing-improved', improved };
  const chosen = [...new Set(chosenIds ?? [])].sort();
  return { correct: JSON.stringify(chosen) === JSON.stringify([...improved].sort()), improved };
}

// ---------- Simulated assistant ----------

/**
 * Build the pre-written "assistant reply" a prompt would get, so the child can SEE what each
 * missing piece does. Nothing is generated: every sentence is authored in the task content.
 * - no request verb  → the assistant asks what to do
 * - no topic         → the reply is about another topic
 * - audience missing or wrong → hard words
 * - length missing or unreasonable → the whole long text plus a "goes on and on" line
 * Returns { kind: 'clarify' | 'answer', lines: string[], overflow: boolean, onTopic, simple }.
 */
export function simulateReply(task, evaluation) {
  if (!evaluation.safety.ok) return null;
  const s = Object.fromEntries(evaluation.criteria.map((c) => [c.id, c.state]));
  if (s.action !== 'met') return { kind: 'clarify', lines: [task.replies.clarify], overflow: false, onTopic: false, simple: true };
  const onTopic = s.topic === 'met';
  const simple = s.audience === 'met';
  const pool = task.replies[onTopic ? (simple ? 'onSimple' : 'onHard') : (simple ? 'offSimple' : 'offHard')];
  if (s.length === 'met') {
    return { kind: 'answer', lines: pool.slice(0, Math.min(evaluation.length, pool.length)), overflow: false, onTopic, simple };
  }
  return { kind: 'answer', lines: [...pool, task.replies.tail], overflow: true, onTopic, simple };
}
