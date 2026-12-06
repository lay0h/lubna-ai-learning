// T12 — Prompt Lab: browser UI (prototype; T03 may re-skin it inside its lesson shell).
// Usage: mountPromptLab(root, { content, onResult, storage })
// Results go to onResult and a window "lubna:activity-result" event (one per lesson).
// storage: { get(): string|null, set(string) }. Defaults to localStorage; T03 can pass its own.
// No AI model is called. Lesson 1 shows pre-authored example answers; lessons 4–5 show a
// "simulated assistant" that picks pre-written replies depending on what the prompt contains.

import {
  buildActivityResult,
  emptyProgress,
  gradeItem,
  lessonStatus,
  parseProgress,
  recordAttempt,
  resumeIndex,
  serializeProgress,
} from './prompt-lab.js';
import { MAX_LENGTH, evaluatePrompt, improvedCriteria, simulateReply } from './prompt-rubric.js';

const STORAGE_KEY = 'lubna.prompt-lab.progress';

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === 'class') node.className = v;
    else if (k === 'html') node.innerHTML = v; // authored content only
    else if (k === 'text') node.textContent = v;
    else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? '' : v);
  }
  for (const c of [].concat(children)) if (c != null && c !== false) node.append(c);
  return node;
}

function localStore() {
  return {
    get() { try { return window.localStorage.getItem(STORAGE_KEY); } catch { return null; } },
    set(v) { try { window.localStorage.setItem(STORAGE_KEY, v); } catch { /* progress lasts this visit only */ } },
  };
}

export function mountPromptLab(root, { content, onResult, storage = localStore() } = {}) {
  if (!content) throw new Error('mountPromptLab needs content');
  root.classList.add('prompt-lab');
  root.setAttribute('dir', 'rtl');
  root.setAttribute('lang', 'ar');

  let progress = parseProgress(storage.get(), content);
  const save = () => storage.set(serializeProgress(progress));
  const setView = (...nodes) => root.replaceChildren(...nodes.filter((n) => n != null && n !== false));
  const rubric = content.rubric;

  function record(lesson, itemId, answer) {
    const res = gradeItem(content, lesson, itemId, answer);
    progress.items[itemId] = recordAttempt(progress.items[itemId], res);
    save();
    return res;
  }

  /** A status line that never relies on colour alone. */
  function feedback() {
    const p = el('p', { class: 'feedback', role: 'status', 'aria-live': 'polite' });
    p.show = (kind, text) => requestAnimationFrame(() => {
      p.className = `feedback ${kind}`;
      p.textContent = (kind === 'ok' ? '✓ ' : kind === 'try' ? '↻ ' : '') + text;
    });
    return p;
  }

  function choices(options, chosenId, okIds, onPick, label) {
    return el('div', { class: 'choices', role: 'group', 'aria-label': label }, options.map((o) => {
      const chosen = chosenId === o.id;
      return el('button', {
        type: 'button', class: `choice${chosen ? (okIds.includes(o.id) ? ' ok' : ' try') : ''}`, 'aria-pressed': String(chosen),
        'data-id': o.id, onclick: () => onPick(o.id),
      }, [o.text]);
    }));
  }

  /** Checklist of rubric criteria: ✓ met, ✗ present but wrong for the goal, ○ missing. */
  function checklist(evaluation, caption) {
    const words = { met: '', mismatch: ' (غير مناسب)', missing: ' (ينقص)' };
    const marks = { met: '✓', mismatch: '✗', missing: '○' };
    return el('div', { class: 'checklist' }, [
      caption ? el('p', { class: 'checklist-cap', text: caption }) : null,
      el('ul', {}, rubric.criteria.map((c, i) => {
        const state = evaluation?.criteria[i]?.state ?? 'missing';
        return el('li', { class: state }, [el('span', { class: 'mark', 'aria-hidden': 'true', text: marks[state] }), c.label + words[state]]);
      })),
    ]);
  }

  /** The simulated assistant's reply, clearly labelled as pre-written. */
  function replyBubble(task, evaluation, who = 'المساعد الذكي') {
    const r = simulateReply(task, evaluation);
    if (!r) return null;
    const notes = [];
    if (r.kind === 'answer' && !r.onTopic) notes.push('الموضوع غير الذي أردته!');
    if (r.kind === 'answer' && !r.simple) notes.push('الكلمات صعبة.');
    if (r.overflow) notes.push('الرد طويل جدًا.');
    return el('div', { class: `reply${r.overflow ? ' long' : ''}` }, [
      el('p', { class: 'reply-who', text: `${who}:` }),
      el('div', { class: 'reply-body' }, r.lines.map((l) => el('p', { text: l }))),
      notes.length ? el('p', { class: 'reply-notes', text: `لاحظ: ${notes.join(' ')}` }) : null,
      el('p', { class: 'example-label', text: content.replyLabel }),
    ]);
  }

  // ---------- Home ----------

  function renderHome() {
    const started = Object.keys(progress.items).length > 0;
    const next = resumeIndex(content, progress);
    setView(
      el('h1', { tabindex: '-1', text: content.title }),
      el('div', { class: 'guide' }, [
        el('div', { class: 'guide-avatar', 'aria-hidden': 'true', text: 'ل' }),
        el('p', { class: 'guide-bubble', html: content.intro }),
      ]),
      started && next != null ? el('button', { type: 'button', class: 'primary resume', text: 'أكمل من حيث توقّفت', onclick: () => renderLesson(next) }) : null,
      el('ol', { class: 'tiles', 'aria-label': 'الدروس' }, content.lessons.map((l, i) => {
        const st = lessonStatus(l, progress);
        return el('li', {}, [el('button', { type: 'button', class: `tile${st.completed ? ' done' : ''}`, onclick: () => renderLesson(i) }, [
          el('span', { class: 'tile-num', 'aria-hidden': 'true', text: String(i + 1) }),
          el('span', { class: 'tile-title', text: l.title }),
          el('span', { class: 'tile-blurb', text: l.blurb }),
          st.completed ? el('span', { class: 'tile-state', text: `✓ ${st.correct} من ${st.total}` }) : null,
        ])]);
      })),
      started ? el('button', { type: 'button', class: 'link', text: 'ابدأ من جديد', onclick: () => { progress = emptyProgress(content); save(); renderHome(); } }) : null,
    );
    root.querySelector('h1').focus();
  }

  // ---------- Lesson frame ----------

  function frame(index, body, { step, total } = {}) {
    const lesson = content.lessons[index];
    const st = lessonStatus(lesson, progress);
    const msg = el('p', { class: 'summary', role: 'status', 'aria-live': 'polite' });
    const nextLesson = index + 1 < content.lessons.length ? index + 1 : null;
    setView(
      el('nav', { class: 'crumbs' }, [el('button', { type: 'button', class: 'link', text: '→ كل الدروس', onclick: renderHome })]),
      el('h1', { text: lesson.title }),
      step ? el('p', { class: 'counter', text: `${step} من ${total}` }) : null,
      body,
      st.completed ? el('div', { class: 'finish' }, [
        el('button', {
          type: 'button', class: 'primary', text: 'أنهيت الدرس',
          onclick: () => {
            const result = buildActivityResult(content, lesson, progress);
            const { score, maxScore, meetsMastery } = result.outcome;
            msg.textContent = meetsMastery ? `أحسنت! ${score} من ${maxScore}.` : `${score} من ${maxScore}. جرّب ما عليه ↻ مرة أخرى.`;
            onResult?.(result);
            window.dispatchEvent(new CustomEvent('lubna:activity-result', { detail: result }));
          },
        }),
        nextLesson != null
          ? el('button', { type: 'button', class: 'secondary', text: `التالي: ${content.lessons[nextLesson].title}`, onclick: () => renderLesson(nextLesson) })
          : el('button', { type: 'button', class: 'secondary', text: 'كل الدروس', onclick: renderHome }),
        msg,
      ]) : null,
    );
  }

  function renderLesson(index, step) {
    const lesson = content.lessons[index];
    ({ compare: renderCompare, missing: renderMissing, build: renderBuild, write: renderWrite, revise: renderRevise })[lesson.type](index, step);
  }

  const firstUnsolved = (lesson, groups) => Math.max(0, groups.findIndex((ids) => ids.some((id) => !progress.items[id]?.correct)));

  // 1. Same task, different prompts
  function renderCompare(index, step, focusSel) {
    const lesson = content.lessons[index];
    const groups = lesson.items.map((i) => [`${i.id}:pick`, `${i.id}:why`]);
    const k = step ?? firstUnsolved(lesson, groups);
    const item = lesson.items[k];
    const pick = progress.items[`${item.id}:pick`];
    const why = progress.items[`${item.id}:why`];
    const fb = feedback();
    const go = (id, value) => {
      const res = record(lesson, id, value);
      renderCompare(index, k, id.endsWith(':pick') && res.correct ? '.why .choice' : `.choice[data-id="${value}"][aria-pressed="true"]`);
      const f = root.querySelector('.feedback');
      if (id.endsWith(':pick')) f.show(res.correct ? 'ok' : 'try', res.correct ? 'صحيح! والآن: لماذا؟' : 'أي نتيجة أقرب لما تريده؟');
      else f.show(res.correct ? 'ok' : 'try', res.correct ? 'أحسنت!' : 'فكّر: ماذا يقول الأمر الأفضل ولا يقوله الآخر؟');
    };
    const card = (key, letter) => el('article', { class: 'prompt-card' }, [
      el('h3', { text: `الأمر ${letter}` }),
      el('p', { class: 'prompt' }, [el('q', { text: item[key].prompt })]),
      el('p', { class: 'answer-cap', text: 'النتيجة:' }),
      el('p', { class: 'sample', text: item[key].answer }),
    ]);
    const solved = pick?.correct && why?.correct;
    const body = el('section', { class: 'panel' }, [
      el('p', { class: 'goal', text: item.goal }),
      el('div', { class: 'pair' }, [card('a', 'أ'), card('b', 'ب')]),
      el('p', { class: 'example-label', text: content.exampleLabel }),
      el('p', { class: 'ask', text: '1. أي أمر أفضل؟' }),
      choices([{ id: 'a', text: 'الأمر أ' }, { id: 'b', text: 'الأمر ب' }], pick?.lastAnswer, [item.better], (v) => go(`${item.id}:pick`, v), 'أي أمر أفضل'),
      pick ? el('p', { class: 'ask', text: '2. لماذا؟' }) : null,
      pick ? el('div', { class: 'why' }, [choices(item.why, why?.lastAnswer, [item.whyCorrect], (v) => go(`${item.id}:why`, v), 'لماذا')]) : null,
      fb,
      solved && k + 1 < lesson.items.length ? el('button', { type: 'button', class: 'primary next', text: 'التالي', onclick: () => renderCompare(index, k + 1) }) : null,
    ]);
    frame(index, body, { step: k + 1, total: lesson.items.length });
    (focusSel && root.querySelector(focusSel))?.focus();
  }

  // 2. Add context
  function renderMissing(index, step) {
    const lesson = content.lessons[index];
    const k = step ?? firstUnsolved(lesson, lesson.items.map((i) => [i.id]));
    const item = lesson.items[k];
    const s = progress.items[item.id];
    const fb = feedback();
    const body = el('section', { class: 'panel' }, [
      el('p', { class: 'goal', text: item.goal }),
      el('p', { class: 'prompt big' }, [el('q', { text: item.prompt })]),
      el('p', { class: 'ask', text: 'ما الذي ينقص هذا الأمر؟' }),
      choices(lesson.options, s?.lastAnswer, [item.missing], (v) => {
        const res = record(lesson, item.id, v);
        renderMissing(index, k);
        root.querySelector(res.correct ? '.next' : `.choice[data-id="${v}"]`)?.focus();
        root.querySelector('.feedback').show(res.correct ? 'ok' : 'try', res.correct ? item.feedback : 'اقرأ الهدف مرة أخرى: ماذا يحتاج المساعد أن يعرف؟');
      }, 'ما الذي ينقص'),
      fb,
      s?.correct && k + 1 < lesson.items.length ? el('button', { type: 'button', class: 'primary next', text: 'التالي', onclick: () => renderMissing(index, k + 1) }) : null,
    ]);
    frame(index, body, { step: k + 1, total: lesson.items.length });
  }

  // 3. Build a prompt from pieces
  function renderBuild(index) {
    const lesson = content.lessons[index];
    const chosen = Object.fromEntries(lesson.parts.map((p) => [p.id, progress.items[`${lesson.id}:${p.id}`]?.lastAnswer ?? null]));
    const text = (p) => p.options.find((o) => o.id === chosen[p.id])?.text;
    const preview = () => [lesson.lead, ...lesson.parts.map((p) => {
      const t = text(p);
      return t && t !== '(بدون)' ? t : (t ? '' : '……');
    })].filter(Boolean).join(' ') + '.';
    const previewNode = el('p', { class: 'prompt big', 'aria-live': 'polite' }, [el('q', { text: preview() })]);
    const results = el('ul', { class: 'part-results' });
    const fb = feedback();
    const rows = lesson.parts.map((p) => el('div', { class: 'build-row' }, [
      el('p', { class: 'ask', text: p.label }),
      el('div', { class: 'choices', role: 'group', 'aria-label': p.label }, p.options.map((o) => el('button', {
        type: 'button', class: 'choice', 'aria-pressed': String(chosen[p.id] === o.id), 'data-id': o.id,
        onclick: (e) => {
          chosen[p.id] = o.id;
          e.currentTarget.parentElement.querySelectorAll('.choice').forEach((b) => b.setAttribute('aria-pressed', String(b === e.currentTarget)));
          previewNode.firstChild.textContent = preview();
        },
      }, [o.text]))),
    ]));
    const check = el('button', {
      type: 'button', class: 'primary', text: 'تحقّق من أمري',
      onclick: () => {
        if (lesson.parts.some((p) => !chosen[p.id])) { fb.show('try', 'اختر قطعة من كل صف أولًا.'); return; }
        const res = lesson.parts.map((p) => ({ p, r: record(lesson, `${lesson.id}:${p.id}`, chosen[p.id]) }));
        renderBuild(index);
        const all = res.every((x) => x.r.correct);
        root.querySelector('.part-results').replaceChildren(...res.map(({ p, r }) => el('li', { class: r.correct ? 'met' : 'not-met' }, [
          el('span', { class: 'mark', 'aria-hidden': 'true', text: r.correct ? '✓' : '↻' }), `${p.label} `, r.correct ? '' : p.tip,
        ])));
        root.querySelector('.feedback').show(all ? 'ok' : 'try', all ? 'أمر واضح! فيه العدد والموضوع ولمن والشكل.' : 'قريب! غيّر القطع التي عليها ↻.');
        root.querySelector(all ? '.finish .primary' : '.build-row .choice')?.focus();
      },
    });
    const body = el('section', { class: 'panel' }, [
      el('p', { class: 'goal', text: lesson.goal }),
      el('p', { class: 'ask', text: 'أمرك:' }),
      previewNode,
      ...rows,
      check,
      results,
      fb,
    ]);
    frame(index, body);
  }

  // Shared prompt box for lessons 4 and 5
  function promptBox(id, initial, label) {
    const area = el('textarea', { id, rows: '3', maxlength: String(MAX_LENGTH), class: 'prompt-input', dir: 'rtl', lang: 'ar' });
    area.value = initial ?? '';
    return { area, node: el('div', { class: 'input-wrap' }, [el('label', { for: id, class: 'ask', text: label }), area]) };
  }

  // 4. Prompt coach: write, see the (simulated) reply, revise until the reply fits the goal
  function renderWrite(index, step) {
    const lesson = content.lessons[index];
    const k = step ?? Math.max(0, lesson.items.findIndex((i) => !progress.items[i.id]?.correct));
    const item = lesson.items[k];
    const task = content.tasks[item.task];
    const s = progress.items[item.id];
    const draft = progress.drafts[item.id];
    const evaluation = draft ? evaluatePrompt(draft, task, rubric) : null;
    const box = promptBox('coach-input', draft, 'اكتب أمرك للمساعد الذكي:');
    const fb = feedback();
    const send = el('button', {
      type: 'button', class: 'primary', text: 'أرسل للمساعد',
      onclick: () => {
        const text = box.area.value;
        const res = record(lesson, item.id, text);
        if (res.blocked) { fb.show('try', content.safetyMessages[res.blocked]); box.area.focus(); return; }
        progress.drafts[item.id] = text.trim();
        save();
        renderWrite(index, k);
        root.querySelector('.feedback').show(res.correct ? 'ok' : 'try', res.correct ? 'ممتاز! الرد مناسب تمامًا لهدفك.' : `المدرب: ${res.evaluation.tip}`);
        root.querySelector(res.correct ? '.next, .finish .primary' : '#coach-input')?.focus();
      },
    });
    const history = s?.history?.length > 1 ? el('p', { class: 'history', text: `محاولاتك: ${s.history.map((n) => `${n}/${rubric.criteria.length}`).join(' ← ')}` }) : null;
    const body = el('section', { class: 'panel' }, [
      el('p', { class: 'goal', text: task.goal }),
      box.node,
      send,
      fb,
      evaluation ? replyBubble(task, evaluation) : null,
      evaluation ? checklist(evaluation, 'المدرب:') : null,
      history,
      s?.correct && k + 1 < lesson.items.length ? el('button', { type: 'button', class: 'primary next', text: 'المهمة التالية', onclick: () => renderWrite(index, k + 1) }) : null,
    ]);
    frame(index, body, { step: k + 1, total: lesson.items.length });
  }

  // 5. Refine and compare: see a friend's prompt and its reply, improve it, then say what improved
  function renderRevise(index) {
    const lesson = content.lessons[index];
    const task = content.tasks[lesson.task];
    const base = lesson.items[0].id;
    const before = evaluatePrompt(lesson.before, task, rubric);
    const draft = progress.drafts[`${base}:improve`];
    const after = draft ? evaluatePrompt(draft, task, rubric) : null;
    const improved = after ? improvedCriteria(before, after) : [];
    const whyState = progress.items[`${base}:why`];
    const box = promptBox('revise-input', draft ?? lesson.before, 'حسّن أمرها:');
    const fb = feedback();
    const send = el('button', {
      type: 'button', class: 'primary', text: 'أرسل للمساعد',
      onclick: () => {
        const text = box.area.value;
        const res = record(lesson, `${base}:improve`, text);
        if (res.blocked) { fb.show('try', content.safetyMessages[res.blocked]); return; }
        progress.drafts[`${base}:improve`] = text.trim();
        save();
        renderRevise(index);
        root.querySelector('.feedback').show(res.correct ? 'ok' : 'try', res.correct ? 'الرد تحسّن! والآن: ماذا أضفت؟' : `لم يتحسّن بعد. ${res.evaluation.tip ?? ''}`);
        root.querySelector(res.correct ? '.justify input' : '#revise-input')?.focus();
      },
    });
    let justify = null;
    if (after && improved.length) {
      const picked = new Set(whyState?.lastAnswer?.chosen ?? []);
      const boxes = rubric.criteria.map((c) => el('label', { class: 'check' }, [
        el('input', { type: 'checkbox', value: c.id, checked: picked.has(c.id) }), c.label,
      ]));
      justify = el('fieldset', { class: 'justify' }, [
        el('legend', { class: 'ask', text: 'ماذا أضفت إلى أمرها؟ (اختر كل ما ينطبق)' }),
        el('div', { class: 'checks' }, boxes),
        el('button', {
          type: 'button', class: 'secondary', text: 'تحقّق',
          onclick: () => {
            const chosen = boxes.map((b) => b.querySelector('input')).filter((i) => i.checked).map((i) => i.value);
            const res = record(lesson, `${base}:why`, { text: draft, chosen });
            renderRevise(index);
            root.querySelector('.feedback').show(res.correct ? 'ok' : 'try', res.correct ? 'أحسنت! شرحت تعديلك بدقة.' : 'قارن القائمتين: ما الذي صار عليه ✓ في أمرك فقط؟');
            root.querySelector(res.correct ? '.finish .primary' : '.justify input')?.focus();
          },
        }),
      ]);
    }
    const done = progress.items[`${base}:why`]?.correct;
    const body = el('section', { class: 'panel' }, [
      el('p', { class: 'goal', text: task.goal }),
      el('p', { class: 'friend' }, [`كتبت ${lesson.friend}: `, el('q', { class: 'prompt', text: lesson.before })]),
      el('details', { class: 'before-reply', open: !after }, [
        el('summary', { text: `ردّ المساعد على ${lesson.friend}` }),
        replyBubble(task, before),
      ]),
      box.node,
      send,
      fb,
      after ? replyBubble(task, after, 'ردّ المساعد على أمرك') : null,
      after ? el('div', { class: 'pair' }, [
        checklist(before, `أمر ${lesson.friend}: ${before.score}/${before.max}`),
        checklist(after, `أمرك: ${after.score}/${after.max}`),
      ]) : null,
      justify,
      done ? el('p', { class: 'closing', text: lesson.closing }) : null,
    ]);
    frame(index, body);
  }

  renderHome();
  return { getProgress: () => structuredClone(progress) };
}
