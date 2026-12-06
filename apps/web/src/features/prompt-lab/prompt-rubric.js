// T12 — Prompt Lab: rule-based Arabic prompt rubric and input safety (no DOM, no AI model).
// The rubric scores what the CHILD wrote against explicit rules. No model output is used as ground truth.
// Rules are deliberately generous and simple; teachers should review edge cases (see README).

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

/** Words without punctuation, normalised. A leading و or ف joined to a word is also kept as a variant. */
export function words(text) {
  return normalizeArabic(text)
    .split(/[\s.,!?؟،؛:«»"'()\[\]{}\-–—…]+/)
    .filter(Boolean);
}

const stripConj = (w) => (w.length > 3 && /^[وف]/.test(w) ? w.slice(1) : w);
/** Variants of a word without one leading و / ف / ب / ل (e.g. «بجملتين» → «جملتين»). */
const variants = (w) => [w, ...(w.length > 3 && /^[وفبل]/.test(w) ? [w.slice(1)] : [])];

// ---------- Safety ----------

export const MAX_LENGTH = 300;
const PERSONAL_PHRASES = ['رقم جوالي', 'رقم هاتفي', 'رقم تلفوني', 'عنواني', 'عنوان بيتي', 'كلمه السر', 'كلمه المرور', 'باسوردي', 'password'];
// Kept short on purpose: only words that are insults in any context. Animal names such as «حمار»
// are not listed, because a child may really want a story about a donkey or a zebra («حمار وحشي»).
const UNKIND_WORDS = ['غبي', 'غبيه', 'اغبياء', 'اكرهك', 'تافه', 'تافهه'];

/**
 * Check a prompt before it is graded or saved.
 * Returns { ok: true } or { ok: false, reason } where reason is
 * 'empty' | 'too-long' | 'personal-info' | 'unkind'. Blocked text is never stored.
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

// ---------- Rubric ----------

const NUMBER_WORDS = ['واحد', 'واحده', 'اثنين', 'اثنتين', 'اثنان', 'ثلاث', 'ثلاثه', 'اربع', 'اربعه', 'خمس', 'خمسه', 'ست', 'سته', 'سبع', 'سبعه', 'ثمان', 'ثماني', 'ثمانيه', 'تسع', 'تسعه', 'عشر', 'عشره'];
const UNIT_STEMS = ['جمل', 'سطر', 'اسطر', 'سطور', 'فقر', 'كلم', 'نقط', 'افكار', 'فكر', 'خطو', 'اسم', 'اسماء', 'سؤال', 'اسئله'];
const DUAL = ['جملتين', 'سطرين', 'فقرتين', 'كلمتين', 'نقطتين', 'فكرتين', 'خطوتين', 'اسمين', 'سؤالين'];

const isNumber = (w) => /^\d+$/.test(w) || NUMBER_WORDS.includes(w);
const isUnit = (w) => UNIT_STEMS.some((u) => w.startsWith(u) || w.startsWith('ب' + u) || w.startsWith('في' + u));

/** Criterion checks. Each gets the normalised words and the normalised text. */
const CHECKS = {
  /** Starts the request with a verb that says what to do. */
  action: (ws, _norm, rule) => ws.some((w) => rule.verbs.some((v) => stripConj(w).startsWith(v))),
  /** Mentions the topic of the task. */
  topic: (_ws, norm, rule) => rule.keywords.some((k) => norm.includes(k)),
  /** Says who the answer is for. */
  audience: (_ws, norm, rule) => rule.keywords.some((k) => norm.includes(k)),
  /** Gives a measurable length: a number before a unit (5 جمل، ثلاث نقاط) or a dual (جملتين). */
  length: (ws) => ws.some((w, i) => (isNumber(w) && ws.slice(i + 1, i + 3).some(isUnit)) || variants(w).some((v) => DUAL.includes(v))),
};

/**
 * Score a prompt against a rubric: { criteria: [{ id, label, tip, ...rule }] }.
 * Returns { safety, criteria: [{ id, met }], score, max, complete, tip }.
 * Pure and deterministic: the same text always gets the same result.
 */
export function evaluatePrompt(text, rubric) {
  const safety = checkSafety(text);
  const max = rubric.criteria.length;
  if (!safety.ok) {
    return { safety, criteria: rubric.criteria.map((c) => ({ id: c.id, met: false })), score: 0, max, complete: false, tip: null };
  }
  const ws = words(text);
  const norm = normalizeArabic(text);
  const criteria = rubric.criteria.map((c) => {
    const check = CHECKS[c.id];
    if (!check) throw new Error(`Unknown criterion ${c.id}`);
    return { id: c.id, met: Boolean(check(ws, norm, c)) };
  });
  const score = criteria.filter((c) => c.met).length;
  const firstMissing = rubric.criteria.find((c, i) => !criteria[i].met);
  return { safety, criteria, score, max, complete: score === max, tip: firstMissing ? firstMissing.tip : null };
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
