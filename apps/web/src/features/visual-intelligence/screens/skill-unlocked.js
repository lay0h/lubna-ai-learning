// Screen 5 — Skill Unlocked: three questions, retries without penalty, 3/3 unlocks Pixel Vision once.
// This screen only reports the result; the platform's progress service grants the reward.
import { buildActivityResult, gradeItem, recordAttempt } from '../pixel-lab.js';
import { choiceOptions, el, feedbackLine, guide, hintButton, nextId } from './common.js';

const GOGGLES_SVG = `<svg viewBox="0 0 120 60" width="120" height="60" aria-hidden="true">
  <rect x="4" y="22" width="112" height="8" rx="4" fill="#1f3b57"/>
  <g stroke="#1f3b57" stroke-width="5">
    <rect x="12" y="10" width="40" height="34" rx="12" fill="#5ec8f2"/>
    <rect x="68" y="10" width="40" height="34" rx="12" fill="#5ec8f2"/>
  </g>
  <g fill="#ffffff" opacity=".9">
    <rect x="20" y="17" width="7" height="7"/><rect x="27" y="24" width="7" height="7"/>
    <rect x="76" y="17" width="7" height="7"/><rect x="83" y="24" width="7" height="7"/>
  </g>
  <rect x="52" y="22" width="16" height="8" fill="#1f3b57"/>
</svg>`;

export function createSkillUnlockedScreen({ lesson, screen, evidence, emit, onResult }) {
  const { items, rewardName } = lesson.assessment;
  let unlocked = false;

  const badge = el('div', { class: 'badge', role: 'status', hidden: true }, [
    el('div', { html: GOGGLES_SVG }),
    el('div', {}, [
      el('p', { class: 'badge-title', text: 'فتحت مهارة: رؤية البكسل!' }),
      el('p', { text: `حصلت على ${rewardName}. أصبحت تعرف كيف يرى الحاسوب الصور.` }),
    ]),
  ]);

  const summary = el('p', { class: 'summary', role: 'status', 'aria-live': 'polite' });
  const devJson = el('pre', { dir: 'ltr' });

  function result() { return buildActivityResult(lesson, evidence); }

  function afterAnswer() {
    const r = result();
    if (r.outcome.meetsMastery && !unlocked) {
      unlocked = true; // shown once; the platform keeps rewards idempotent per student/skill
      badge.hidden = false;
    }
    finish.disabled = !r.completed;
    emit();
  }

  const questions = items.map((item, i) => {
    const qId = nextId('sq');
    const options = choiceOptions(item.options, qId);
    const fb = feedbackLine();
    const hint = hintButton(item.hints, () => {
      const s = evidence.assessment[item.id] ?? {};
      evidence.assessment[item.id] = { ...s, hintsUsed: (s.hintsUsed ?? 0) + 1 };
    });
    const check = el('button', {
      type: 'button', class: 'primary', text: 'تحقّق',
      onclick: () => {
        const res = gradeItem(item, options.get());
        if (res.reason === 'no-answer') { fb.show('info', 'اختر إجابة أولًا.'); return; }
        evidence.assessment[item.id] = recordAttempt(evidence.assessment[item.id], res);
        fb.show(res.correct ? 'ok' : 'try', res.correct ? item.feedback.correct : item.feedback.incorrect);
        afterAnswer();
      },
    });
    return el('article', { class: 'question' }, [
      el('h3', { id: qId, html: `<span class="qnum">${i + 1}</span> ${item.prompt}` }),
      options.node,
      el('div', { class: 'actions' }, [check, hint.button]),
      hint.list,
      fb.node,
    ]);
  });

  const finish = el('button', {
    type: 'button', class: 'primary', text: 'أنهيت الدرس', disabled: true,
    onclick: () => {
      const r = result();
      const { score, maxScore, meetsMastery } = r.outcome;
      summary.textContent = meetsMastery
        ? `أحسنت! أجبت ${score} من ${maxScore} إجابات صحيحة.`
        : `أجبت ${score} من ${maxScore}. يمكنك تعديل إجاباتك والمحاولة مرة أخرى بلا أي خصم.`;
      devJson.textContent = JSON.stringify(r, null, 2);
      onResult?.(r);
      window.dispatchEvent(new CustomEvent('lubna:activity-result', { detail: r }));
    },
  });

  return {
    node: el('div', { class: 'screen-body' }, [
      guide(screen.dialogue),
      ...questions,
      badge,
      el('div', { class: 'finish' }, [
        finish,
        summary,
        el('details', { class: 'dev' }, [el('summary', { text: 'للمطوّرين: نتيجة النشاط (JSON)' }), devJson]),
      ]),
    ]),
  };
}
