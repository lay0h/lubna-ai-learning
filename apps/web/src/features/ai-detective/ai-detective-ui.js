// T11 — AI Detective & Evidence: browser UI.
// Usage: mountAIDetective(root, { content, onResult, storage })
// Results go to onResult and a window "lubna:activity-result" event (one per case).
// storage: { get(): string|null, set(string) }. Defaults to localStorage; T03 can pass its own.

import {
  NO_EVIDENCE,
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

function guide(lines) {
  return el('div', { class: 'guide' }, [
    el('div', { class: 'guide-avatar', 'aria-hidden': 'true', text: 'ل' }),
    el('div', { class: 'guide-bubble' }, [el('p', { class: 'guide-name', text: 'لبنى' }), ...lines.map((l) => el('p', { html: l }))]),
  ]);
}

function sourceLink(source) {
  return el('p', { class: 'source' }, [
    'المرجع: ',
    el('a', { href: source.url, target: '_blank', rel: 'noopener noreferrer', dir: 'ltr' }, [source.name]),
    source.language === 'en' ? ' (بالإنجليزية)' : '',
  ]);
}

function feedbackLine() {
  const p = el('p', { class: 'feedback', role: 'status', 'aria-live': 'polite' });
  return {
    node: p,
    show(kind, text) {
      p.className = `feedback ${kind}`;
      p.textContent = (kind === 'ok' ? '✓ ' : kind === 'try' ? '↻ ' : '') + text;
    },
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

  function renderHome() {
    const started = Object.keys(progress.items).length > 0;
    const next = resumeIndex(content, progress);
    const cards = content.cases.map((c, i) => {
      const st = caseStatus(c, progress);
      const open = isUnlocked(content, c, progress);
      const state = !open ? 'مقفلة: أنهِ القضايا الأربع أولًا'
        : st.completed ? `✓ أُغلقت القضية: ${st.correct} من ${st.total}`
          : st.answered ? `أجبت ${st.answered} من ${st.total}` : 'لم تبدأ بعد';
      return el('li', {}, [el('button', {
        type: 'button', class: `activity-card${st.completed ? ' done' : ''}${open ? '' : ' locked'}`,
        disabled: !open, onclick: () => renderCase(i),
      }, [
        el('span', { class: 'card-num', text: open ? String(i + 1) : '🔒', 'aria-hidden': 'true' }),
        el('span', { class: 'card-title', text: c.title }),
        el('span', { class: 'card-blurb', text: c.blurb }),
        el('span', { class: 'card-state', text: state }),
      ])]);
    });
    setView(
      el('header', {}, [el('p', { class: 'eyebrow', text: 'الصف الرابع' }), el('h1', { tabindex: '-1', text: content.title })]),
      guide(content.intro),
      verdictGuide(),
      started && next != null
        ? el('p', {}, [el('button', { type: 'button', class: 'primary', text: 'أكمل من حيث توقّفت', onclick: () => renderCase(next) })])
        : null,
      el('ol', { class: 'activity-list', 'aria-label': 'القضايا' }, cards),
      started ? el('p', {}, [el('button', {
        type: 'button', class: 'link', text: 'ابدأ من جديد',
        onclick: () => { progress = emptyProgress(content); save(); renderHome(); },
      })]) : null,
    );
    root.querySelector('h1').focus();
  }

  function verdictGuide() {
    return el('section', { class: 'verdict-guide', 'aria-label': 'دليل المحقق' }, [
      el('h2', { text: 'دليل المحقق' }),
      el('dl', {}, content.verdicts.flatMap((v) => [
        el('dt', { class: `v-${v.id}`, text: v.text }), el('dd', { text: v.explain }),
      ])),
    ]);
  }

  function renderCase(index) {
    const detectiveCase = content.cases[index];
    const finish = el('button', { type: 'button', class: 'primary', text: 'أغلقت القضية' });
    const summary = el('p', { class: 'summary', role: 'status', 'aria-live': 'polite' });
    const refreshFinish = () => { finish.disabled = !caseStatus(detectiveCase, progress).completed; };

    const board = el('section', { class: 'evidence-board', 'aria-labelledby': 'board-title' }, [
      el('h2', { id: 'board-title', text: 'بطاقات الأدلة' }),
      el('p', { class: 'muted small-note', text: 'صفحات قصيرة من كتاب العلوم. المراجع للمعلّم (بالإنجليزية).' }),
      ...detectiveCase.evidence.map((e) => el('article', { class: 'evidence-card', id: `card-${e.id}` }, [
        el('h3', { class: 'card-letter', text: `بطاقة «${e.title}»` }),
        el('p', { class: 'card-text', text: e.text }),
        sourceLink(e.source),
      ])),
    ]);

    // The child's question and the assistant's whole answer, sentence by sentence.
    const sentenceMarks = {};
    const chat = el('section', { class: 'chat', 'aria-label': 'السؤال وإجابة المساعد' }, [
      el('div', { class: 'bubble kid' }, [
        el('p', { class: 'who', text: `سألت ${detectiveCase.asker}:` }),
        el('p', { class: 'said', text: detectiveCase.question }),
      ]),
      el('div', { class: 'bubble bot' }, [
        el('p', { class: 'who', text: 'أجاب المساعد الذكي:' }),
        el('p', { class: 'said' }, detectiveCase.claims.flatMap((c, i) => {
          const mark = el('span', { class: 'sent-mark', 'aria-hidden': 'true' });
          sentenceMarks[c.id] = mark;
          return [i ? ' ' : null, el('a', { class: 'sentence', href: `#claim-${c.id}` }, [
            el('span', { class: 'sent-num', text: String(i + 1) }), c.text, mark,
          ])];
        })),
        el('p', { class: 'ai-label', text: content.aiLabel }),
      ]),
    ]);
    const refreshMarks = () => {
      for (const c of detectiveCase.claims) sentenceMarks[c.id].textContent = claimSolved(c.id, progress) ? ' ✓' : '';
    };

    const claims = detectiveCase.claims.map((claim, k) => {
      const vItem = { id: verdictItemId(claim.id), type: 'verdict', claimId: claim.id };
      const eItem = { id: evidenceItemId(claim.id), type: 'evidence', claimId: claim.id };
      const titleId = `claim-${claim.id}`;
      const rationale = el('div', { class: 'rationale', hidden: true });

      function answerGroup(item, options, labelText, okText, tryText) {
        const groupLabelId = `${item.id}-label`;
        const fb = feedbackLine();
        const buttons = options.map((o) => el('button', {
          type: 'button', class: 'answer', 'aria-pressed': 'false', 'data-value': o.id,
          onclick: () => {
            const res = gradeItem(detectiveCase, item, o.id);
            progress.items[item.id] = recordAttempt(progress.items[item.id], res);
            save();
            show();
            refreshFinish();
            refreshMarks();
          },
        }, [el('span', { class: 'mark', 'aria-hidden': 'true' }), el('span', { text: o.text })]));
        function show() {
          const s = progress.items[item.id];
          if (!s?.lastAnswer) return;
          const ok = gradeItem(detectiveCase, item, s.lastAnswer).correct;
          for (const b of buttons) {
            const chosen = b.dataset.value === s.lastAnswer;
            b.setAttribute('aria-pressed', String(chosen));
            b.classList.toggle('ok', chosen && ok);
            b.classList.toggle('try', chosen && !ok);
            b.querySelector('.mark').textContent = chosen ? (ok ? '✓' : '↻') : '';
          }
          fb.show(ok ? 'ok' : 'try', ok ? okText : tryText);
          showRationale();
        }
        const node = el('div', { class: 'step' }, [
          el('p', { class: 'step-label', id: groupLabelId, text: labelText }),
          el('div', { class: 'answers', role: 'group', 'aria-labelledby': `${titleId} ${groupLabelId}` }, buttons),
          fb.node,
        ]);
        return { node, show };
      }

      function showRationale() {
        if (!claimSolved(claim.id, progress)) return;
        const card = detectiveCase.evidence.find((e) => e.id === claim.evidenceId);
        rationale.replaceChildren(
          el('p', { class: 'rationale-title', text: 'لماذا؟' }),
          el('p', { text: claim.rationale }),
          card ? sourceLink(card.source) : null,
        );
        rationale.hidden = false;
      }

      const verdict = answerGroup(vItem, content.verdicts,
        'الخطوة 1: ما حكمك على هذه الجملة؟', 'حكم صحيح!',
        'ارجع إلى البطاقات: هل توجد بطاقة تقول الشيء نفسه؟ أم عكسه؟ أم لا تتحدث عنه أبدًا؟');
      const evidence = answerGroup(eItem,
        [...detectiveCase.evidence.map((e) => ({ id: e.id, text: `بطاقة «${e.title}»` })), { id: NO_EVIDENCE, text: content.noEvidence.text }],
        'الخطوة 2: أي بطاقة تحسمها؟', 'هذا هو الدليل الصحيح!',
        'اقرأ البطاقة مرة أخرى: هل تثبت الجملة أو تنفيها فعلًا، أم تتحدث عن شيء قريب منها فقط؟');
      verdict.show();
      evidence.show();

      return el('article', { class: 'claim', id: `claim-${claim.id}` }, [
        el('h3', { id: titleId }, [
          el('span', { class: 'qnum', text: String(k + 1) }), ' ',
          el('span', { class: 'claim-intro', text: 'الجملة: ' }),
          el('q', { class: 'claim-text', text: claim.text }),
        ]),
        verdict.node,
        evidence.node,
        rationale,
      ]);
    });

    finish.addEventListener('click', () => {
      const result = buildActivityResult(content, detectiveCase, progress);
      const { score, maxScore, meetsMastery } = result.outcome;
      summary.textContent = meetsMastery
        ? `أحسنت أيها المحقق! ${score} من ${maxScore} إجابات صحيحة.`
        : `${score} من ${maxScore}. ارجع إلى الأسئلة التي عليها ↻ وافحص الأدلة مرة أخرى.`;
      onResult?.(result);
      window.dispatchEvent(new CustomEvent('lubna:activity-result', { detail: result }));
    });
    refreshFinish();
    refreshMarks();

    setView(
      el('nav', { class: 'crumbs' }, [el('button', { type: 'button', class: 'link', text: '→ كل القضايا', onclick: renderHome })]),
      el('h1', { tabindex: '-1', text: detectiveCase.title }),
      chat,
      detectiveCase.caseNote ? el('p', { class: 'case-note', role: 'note', text: detectiveCase.caseNote }) : null,
      el('p', { class: 'instructions', text: 'افحص كل جملة: احكم عليها أولًا، ثم اختر البطاقة التي تحسمها.' }),
      el('div', { class: 'case-layout' }, [board, el('div', { class: 'claims' }, claims)]),
      el('div', { class: 'finish' }, [
        el('div', { class: 'actions' }, [
          finish,
          el('button', { type: 'button', class: 'secondary', text: 'العودة إلى القضايا', onclick: renderHome }),
        ]),
        summary,
      ]),
    );
    root.querySelector('h1').focus();
  }

  renderHome();
  return { getProgress: () => structuredClone(progress) };
}
