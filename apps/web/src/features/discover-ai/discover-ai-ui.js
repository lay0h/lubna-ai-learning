// T02 — Discover AI: browser UI.
// Usage: mountDiscoverAI(root, { content, onResult, storage })
// Results go to onResult and a window "lubna:activity-result" event (one per activity).
// storage: { get(): string|null, set(string) }. Defaults to localStorage; T03 can pass its own.

import {
  activityStatus,
  buildActivityResult,
  emptyProgress,
  gradeItem,
  parseProgress,
  recordAttempt,
  resumeIndex,
  serializeProgress,
} from './discover-ai.js';

const STORAGE_KEY = 'lubna.discover-ai.progress';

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
    set(v) { try { window.localStorage.setItem(STORAGE_KEY, v); } catch { /* storage unavailable: progress lasts this visit only */ } },
  };
}

function guide(lines) {
  return el('div', { class: 'guide' }, [
    el('div', { class: 'guide-avatar', 'aria-hidden': 'true', text: 'ل' }),
    el('div', { class: 'guide-bubble' }, [el('p', { class: 'guide-name', text: 'لبنى' }), ...lines.map((l) => el('p', { html: l }))]),
  ]);
}

export function mountDiscoverAI(root, { content, onResult, storage = localStore() } = {}) {
  if (!content) throw new Error('mountDiscoverAI needs content');
  root.classList.add('discover-ai');
  root.setAttribute('dir', 'rtl');
  root.setAttribute('lang', 'ar');

  let progress = parseProgress(storage.get(), content);
  const setView = (...nodes) => root.replaceChildren(...nodes.filter((n) => n != null && n !== false));
  const save = () => storage.set(serializeProgress(progress));

  function renderHome() {
    const started = Object.keys(progress.items).length > 0;
    const next = resumeIndex(content, progress);
    const cards = content.activities.map((a, i) => {
      const st = activityStatus(a, progress);
      const state = st.completed ? `✓ أنهيته: ${st.correct} من ${st.total}` : st.answered ? `أجبت ${st.answered} من ${st.total}` : 'لم تبدأ بعد';
      return el('li', {}, [el('button', {
        type: 'button', class: `activity-card${st.completed ? ' done' : ''}`, onclick: () => renderActivity(i),
      }, [
        el('span', { class: 'card-num', text: String(i + 1), 'aria-hidden': 'true' }),
        el('span', { class: 'card-title', text: a.title }),
        el('span', { class: 'card-blurb', text: a.blurb }),
        el('span', { class: 'card-state', text: state }),
      ])]);
    });
    setView(
      el('header', {}, [el('p', { class: 'eyebrow', text: 'الصف الرابع' }), el('h1', { tabindex: '-1', text: content.title })]),
      guide(content.intro),
      started && next != null
        ? el('p', {}, [el('button', { type: 'button', class: 'primary', text: 'أكمل من حيث توقّفت', onclick: () => renderActivity(next) })])
        : null,
      el('ol', { class: 'activity-list', 'aria-label': 'الأنشطة' }, cards),
      started ? el('p', {}, [el('button', {
        type: 'button', class: 'link', text: 'ابدأ من جديد',
        onclick: () => { progress = emptyProgress(content); save(); renderHome(); },
      })]) : null,
    );
    root.querySelector('h1').focus();
  }

  function renderActivity(index) {
    const activity = content.activities[index];
    const finish = el('button', { type: 'button', class: 'primary', text: 'أنهيت النشاط' });
    const summary = el('p', { class: 'summary', role: 'status', 'aria-live': 'polite' });
    const refreshFinish = () => { finish.disabled = !activityStatus(activity, progress).completed; };

    const questions = activity.items.map((item, k) => {
      const promptId = `q-${item.id}`;
      const fb = el('p', { class: 'feedback', role: 'status', 'aria-live': 'polite' });
      const buttons = item.options.map((o) => el('button', {
        type: 'button', class: 'answer', 'aria-pressed': 'false', 'data-id': o.id,
        onclick: () => answer(o.id),
      }, [el('span', { class: 'mark', 'aria-hidden': 'true' }), el('span', { text: o.text })]));

      function show(state) {
        if (!state?.lastAnswer) return;
        const ok = state.lastAnswer === item.correctOptionId;
        for (const b of buttons) {
          const chosen = b.dataset.id === state.lastAnswer;
          b.setAttribute('aria-pressed', String(chosen));
          b.classList.toggle('ok', chosen && ok);
          b.classList.toggle('try', chosen && !ok);
          b.querySelector('.mark').textContent = chosen ? (ok ? '✓' : '↻') : '';
        }
        fb.className = `feedback ${ok ? 'ok' : 'try'}`;
        fb.textContent = (ok ? '✓ ' : '↻ ') + (ok ? item.feedback.correct : item.feedback.incorrect);
      }
      function answer(optionId) {
        const res = gradeItem(item, optionId);
        progress.items[item.id] = recordAttempt(progress.items[item.id], res);
        save();
        show(progress.items[item.id]);
        refreshFinish();
      }
      show(progress.items[item.id]);

      return el('article', { class: 'question' }, [
        el('h3', { id: promptId }, [el('span', { class: 'qnum', text: String(k + 1) }), ' ', item.prompt]),
        el('div', { class: 'answers', role: 'group', 'aria-labelledby': promptId }, buttons),
        fb,
      ]);
    });

    finish.addEventListener('click', () => {
      const result = buildActivityResult(content, activity, progress);
      const { score, maxScore, meetsMastery } = result.outcome;
      summary.textContent = meetsMastery
        ? `أحسنت! أجبت ${score} من ${maxScore} إجابات صحيحة.`
        : `أجبت ${score} من ${maxScore}. ارجع إلى الأسئلة التي عليها ↻ وجرّب مرة أخرى.`;
      progress.reported[activity.activityId] = result.eventId;
      save();
      onResult?.(result);
      window.dispatchEvent(new CustomEvent('lubna:activity-result', { detail: result }));
    });
    refreshFinish();

    const nextIndex = index + 1 < content.activities.length ? index + 1 : null;
    setView(
      el('nav', { class: 'crumbs' }, [el('button', { type: 'button', class: 'link', text: '→ كل الأنشطة', onclick: renderHome })]),
      el('h1', { tabindex: '-1', text: activity.title }),
      el('p', { class: 'muted small', text: content.examplesNote }),
      el('p', { class: 'instructions', text: activity.instructions }),
      ...questions,
      el('div', { class: 'finish' }, [
        el('div', { class: 'actions' }, [
          finish,
          nextIndex != null
            ? el('button', { type: 'button', class: 'secondary', text: `النشاط التالي: ${content.activities[nextIndex].title}`, onclick: () => renderActivity(nextIndex) })
            : el('button', { type: 'button', class: 'secondary', text: 'العودة إلى الأنشطة', onclick: renderHome }),
        ]),
        summary,
      ]),
    );
    root.querySelector('h1').focus();
  }

  renderHome();
  return { getProgress: () => structuredClone(progress) };
}
