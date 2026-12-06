// T11 — AI Detective & Evidence: browser UI (prototype; T03 may re-skin it inside its lesson shell).
// Usage: mountAIDetective(root, { content, onResult, storage })
// Results go to onResult and a window "lubna:activity-result" event (one per case).
// storage: { get(): string|null, set(string) }. Defaults to localStorage; T03 can pass its own.
//
// Layout: one sentence at a time. The evidence step appears only after a verdict is chosen,
// so the student sees one small decision at a time.

import {
  NO_EVIDENCE,
  allCasesCompleted,
  buildActivityResult,
  caseStatus,
  claimSolved,
  emptyProgress,
  evidenceItemId,
  gradeItem,
  isUnlocked,
  parseProgress,
  recordAttempt,
  resumeIndex,
  serializeProgress,
  verdictItemId,
} from './ai-detective.js';

const STORAGE_KEY = 'lubna.ai-detective.progress';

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

export function mountAIDetective(root, { content, onResult, storage = localStore() } = {}) {
  if (!content) throw new Error('mountAIDetective needs content');
  root.classList.add('ai-detective');
  root.setAttribute('dir', 'rtl');
  root.setAttribute('lang', 'ar');

  let progress = parseProgress(storage.get(), content);
  const save = () => storage.set(serializeProgress(progress));
  const setView = (...nodes) => root.replaceChildren(...nodes.filter((n) => n != null && n !== false));

  // ---------- Home ----------

  function renderHome() {
    const started = Object.keys(progress.items).length > 0;
    const next = resumeIndex(content, progress);
    const tiles = content.cases.map((c, i) => {
      const st = caseStatus(c, progress);
      const open = isUnlocked(content, c, progress);
      const state = !open ? '🔒 بعد القضايا الأربع' : st.completed ? `✓ ${st.correct} من ${st.total}` : '';
      return el('li', {}, [el('button', {
        type: 'button', class: `case-tile${st.completed ? ' done' : ''}${open ? '' : ' locked'}`,
        disabled: !open, onclick: () => renderCase(i),
      }, [
        el('span', { class: 'tile-title', text: c.title }),
        el('span', { class: 'tile-blurb', text: c.blurb }),
        state ? el('span', { class: 'tile-state', text: state }) : null,
      ])]);
    });
    setView(
      el('h1', { tabindex: '-1', text: content.title }),
      el('div', { class: 'guide' }, [
        el('div', { class: 'guide-avatar', 'aria-hidden': 'true', text: 'ل' }),
        el('p', { class: 'guide-bubble', html: content.intro.join(' ') }),
      ]),
      started && next != null
        ? el('button', { type: 'button', class: 'primary resume', text: 'أكمل من حيث توقّفت', onclick: () => renderCase(next) })
        : null,
      el('ol', { class: 'case-grid', 'aria-label': 'القضايا' }, tiles),
      allCasesCompleted(content, progress)
        ? el('button', { type: 'button', class: 'primary habit-open', text: content.takeaway.title, onclick: renderTakeaway })
        : null,
      started ? el('button', {
        type: 'button', class: 'link', text: 'ابدأ من جديد',
        onclick: () => { progress = emptyProgress(content); save(); renderHome(); },
      }) : null,
    );
    root.querySelector('h1').focus();
  }

  // ---------- One case, one sentence at a time ----------

  /**
   * @param after optional { message: {kind, text}, focus: CSS selector } from the last answer
   */
  function renderCase(caseIndex, claimIndex, after = null) {
    const dc = content.cases[caseIndex];
    const firstOpen = dc.claims.findIndex((c) => !claimSolved(c.id, progress));
    const k = claimIndex ?? (firstOpen === -1 ? 0 : firstOpen);
    const claim = dc.claims[k];
    const vItem = { id: verdictItemId(claim.id), type: 'verdict', claimId: claim.id };
    const eItem = { id: evidenceItemId(claim.id), type: 'evidence', claimId: claim.id };
    const status = caseStatus(dc, progress);
    const solved = claimSolved(claim.id, progress);
    const showEvidence = (progress.items[vItem.id]?.attempts ?? 0) > 0;
    const nextOpen = dc.claims.findIndex((c, i) => i !== k && !claimSolved(c.id, progress));

    // The child's question and the assistant's answer; the current sentence is highlighted.
    const chat = el('div', { class: 'chat' }, [
      el('p', { class: 'bubble kid' }, [el('b', { text: `${dc.asker}: ` }), dc.question]),
      el('div', { class: 'bubble bot' }, [
        el('p', { class: 'said' }, [el('b', { text: 'المساعد الذكي: ' }), ...dc.claims.flatMap((c, i) => {
          const done = claimSolved(c.id, progress);
          return [i ? ' ' : null, el('button', {
            type: 'button', class: `sentence${i === k ? ' current' : ''}${done ? ' solved' : ''}`,
            'aria-current': i === k ? 'true' : null,
            'aria-label': `الجملة ${i + 1}${done ? '، تم حلّها' : ''}: ${c.text}`,
            onclick: () => renderCase(caseIndex, i),
          }, [c.text, done ? el('span', { class: 'tick', 'aria-hidden': 'true', text: ' ✓' }) : null])];
        })]),
        el('p', { class: 'ai-label', text: content.aiLabel }),
      ]),
    ]);

    const cards = el('div', { class: 'cards', role: 'list', 'aria-label': 'بطاقات الأدلة' },
      dc.evidence.map((e) => el('article', { class: 'ev', role: 'listitem' }, [
        el('h3', { text: e.title }),
        el('p', { text: e.text }),
        el('a', {
          class: 'ref', href: e.source.url, target: '_blank', rel: 'noopener noreferrer',
          'aria-label': `مرجع بطاقة ${e.title}، للمعلّم، بالإنجليزية: ${e.source.name}`, text: 'المرجع',
        }),
      ])));

    function choiceRow(item, options, name) {
      const s = progress.items[item.id];
      const ok = s?.lastAnswer != null && gradeItem(dc, item, s.lastAnswer).correct;
      return el('div', { class: `choices ${name}`, role: 'group', 'aria-label': name === 'verdict' ? 'الحكم' : 'البطاقة' },
        options.map((o) => {
          const chosen = s?.lastAnswer === o.id;
          return el('button', {
            type: 'button', class: `choice${chosen ? (ok ? ' ok' : ' try') : ''}`, 'aria-pressed': String(chosen),
            onclick: () => answer(item, o.id),
          }, [o.symbol ? el('span', { class: 'sym', 'aria-hidden': 'true', text: o.symbol }) : null, o.text]);
        }));
    }

    function answer(item, value) {
      const res = gradeItem(dc, item, value);
      progress.items[item.id] = recordAttempt(progress.items[item.id], res);
      save();
      let message;
      let focus;
      if (item.type === 'verdict') {
        message = res.correct ? { kind: 'ok', text: 'صحيح! الآن: أي بطاقة تحسمها؟' } : { kind: 'try', text: 'اقرأ البطاقات مرة أخرى.' };
        focus = res.correct ? '.choices.evidence .choice' : '.choices.verdict .choice[aria-pressed="true"]';
      } else if (res.correct) {
        message = { kind: 'ok', text: 'أحسنت!' };
        focus = '.panel .next, .finish .primary';
      } else {
        message = { kind: 'try', text: 'هل هذه البطاقة تتحدث عن الجملة نفسها؟' };
        focus = '.choices.evidence .choice[aria-pressed="true"]';
      }
      renderCase(caseIndex, k, { message, focus });
    }

    const feedback = el('p', { class: 'feedback', role: 'status', 'aria-live': 'polite' });

    const panel = el('section', { class: 'panel', 'aria-labelledby': 'step-title' }, [
      el('p', { class: 'counter', text: `الجملة ${k + 1} من ${dc.claims.length}` }),
      el('h2', { id: 'step-title', tabindex: '-1' }, [el('q', { text: claim.text })]),
      el('p', { class: 'ask', text: '1. ما حكمك؟' }),
      choiceRow(vItem, content.verdicts, 'verdict'),
      showEvidence ? el('p', { class: 'ask', text: '2. أي بطاقة تحسمها؟' }) : null,
      showEvidence ? choiceRow(eItem, [...dc.evidence.map((e) => ({ id: e.id, text: e.title })), { id: NO_EVIDENCE, text: content.noEvidence.text }], 'evidence') : null,
      feedback,
      solved ? el('p', { class: 'why' }, [el('b', { text: 'لماذا؟ ' }), claim.rationale]) : null,
      solved && nextOpen !== -1 ? el('button', { type: 'button', class: 'primary next', text: 'الجملة التالية', onclick: () => renderCase(caseIndex, nextOpen) }) : null,
      el('details', { class: 'help' }, [
        el('summary', { text: 'ماذا تعني الأحكام؟' }),
        el('ul', {}, content.verdicts.map((v) => el('li', {}, [el('b', { text: `${v.symbol} ${v.text}: ` }), v.explain]))),
      ]),
    ]);

    const finishMsg = el('p', { class: 'summary', role: 'status', 'aria-live': 'polite' });
    const finish = status.completed ? el('div', { class: 'finish' }, [
      el('button', {
        type: 'button', class: 'primary', text: 'أغلقت القضية',
        onclick: () => {
          const result = buildActivityResult(content, dc, progress);
          const { score, maxScore, meetsMastery } = result.outcome;
          finishMsg.textContent = meetsMastery ? `أحسنت أيها المحقق! ${score} من ${maxScore}.` : `${score} من ${maxScore}. ارجع إلى الجمل التي ليس عليها ✓.`;
          onResult?.(result);
          window.dispatchEvent(new CustomEvent('lubna:activity-result', { detail: result }));
        },
      }),
      allCasesCompleted(content, progress)
        ? el('button', { type: 'button', class: 'secondary', text: content.takeaway.title, onclick: renderTakeaway })
        : el('button', { type: 'button', class: 'secondary', text: 'كل القضايا', onclick: renderHome }),
      finishMsg,
    ]) : null;

    setView(
      el('nav', { class: 'crumbs' }, [el('button', { type: 'button', class: 'link', text: '→ كل القضايا', onclick: renderHome })]),
      el('h1', { text: dc.title }),
      chat,
      dc.caseNote ? el('p', { class: 'case-note', role: 'note', text: dc.caseNote }) : null,
      el('div', { class: 'work' }, [panel, cards]),
      finish,
    );

    if (after) {
      // Set the message after the live region is in the page so screen readers announce it.
      requestAnimationFrame(() => {
        feedback.className = `feedback ${after.message.kind}`;
        feedback.textContent = (after.message.kind === 'ok' ? '✓ ' : '↻ ') + after.message.text;
      });
      (root.querySelector(after.focus) ?? root.querySelector('#step-title'))?.focus();
    } else {
      root.querySelector('#step-title')?.focus();
    }
  }

  // ---------- Closing habit ----------

  function renderTakeaway() {
    const t = content.takeaway;
    const fb = el('p', { class: 'feedback', role: 'status', 'aria-live': 'polite' });
    const buttons = t.practice.options.map((o) => el('button', {
      type: 'button', class: 'choice', 'aria-pressed': 'false',
      onclick: () => {
        const ok = o.id === t.practice.correctOptionId;
        for (const b of buttons) { b.setAttribute('aria-pressed', 'false'); b.classList.remove('ok', 'try'); }
        btnFor[o.id].setAttribute('aria-pressed', 'true');
        btnFor[o.id].classList.add(ok ? 'ok' : 'try');
        fb.className = `feedback ${ok ? 'ok' : 'try'}`;
        fb.textContent = (ok ? '✓ ' : '↻ ') + (ok ? t.practice.feedback.correct : t.practice.feedback.incorrect);
        closing.hidden = !ok;
      },
    }, [o.text]));
    const btnFor = Object.fromEntries(t.practice.options.map((o, i) => [o.id, buttons[i]]));
    const closing = el('p', { class: 'habit-closing', text: t.closing, hidden: true });
    setView(
      el('nav', { class: 'crumbs' }, [el('button', { type: 'button', class: 'link', text: '→ كل القضايا', onclick: renderHome })]),
      el('h1', { tabindex: '-1', text: t.title }),
      el('section', { class: 'habit', 'aria-labelledby': 'habit-intro' }, [
        el('p', { id: 'habit-intro', class: 'habit-intro', text: t.intro }),
        el('ol', { class: 'habit-steps' }, t.steps.map((step) => el('li', { text: step }))),
      ]),
      el('section', { class: 'panel habit-try', 'aria-labelledby': 'habit-q' }, [
        el('p', { class: 'counter', text: 'جرّب العادة' }),
        el('h2', { id: 'habit-q', text: t.practice.prompt }),
        el('div', { class: 'choices', role: 'group', 'aria-labelledby': 'habit-q' }, buttons),
        fb,
        closing,
      ]),
    );
    root.querySelector('h1').focus();
  }

  renderHome();
  return { getProgress: () => structuredClone(progress) };
}
