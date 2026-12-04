// Screen 3 — Colour Lab: mix light with three sliders to match yellow, cyan and white (±5 per channel).
import { gradeItem, recordAttempt, toCss } from '../pixel-lab.js';
import { el, feedbackLine, guide, hintButton, rgbControls } from './common.js';

export function createColourLabScreen({ lesson, screen, evidence, emit }) {
  const { targets, note } = lesson.colourLab;
  let active = targets[0];

  const mine = el('span', { class: 'swatch huge', 'aria-hidden': 'true' });
  const goal = el('span', { class: 'swatch huge', 'aria-hidden': 'true' });
  const goalLabel = el('span');
  const mixer = rgbControls({ r: 0, g: 0, b: 0 }, (c) => { mine.style.backgroundColor = toCss(c); }, 'cl');
  mine.style.backgroundColor = toCss(mixer.get());
  const fb = feedbackLine();
  const noteBox = el('p', { class: 'note', html: note, hidden: true });

  // One hint list per target so switching keeps what was already shown.
  const hintParts = Object.fromEntries(targets.map((t) => [t.id, hintButton(t.hints, () => {
    const s = evidence.practice[t.id] ?? {};
    evidence.practice[t.id] = { ...s, hintsUsed: (s.hintsUsed ?? 0) + 1 };
    emit();
  })]));
  const hintSlot = el('div', { class: 'hint-slot' });

  const chips = targets.map((t) => {
    const done = el('span', { class: 'done-mark', 'aria-hidden': 'true' });
    const btn = el('button', {
      type: 'button', class: 'chip', 'aria-pressed': 'false',
      onclick: () => choose(t),
    }, [el('span', { class: 'swatch tiny', style: `background:${toCss(t.target)}`, 'aria-hidden': 'true' }),
      el('span', { text: t.name }), done]);
    return { t, btn, done };
  });

  function refreshChips() {
    for (const { t, btn, done } of chips) {
      const ok = evidence.practice[t.id]?.correct;
      btn.setAttribute('aria-pressed', String(t === active));
      btn.setAttribute('aria-label', `${t.name}${ok ? '، تم' : ''}`);
      done.textContent = ok ? '✓' : '';
    }
  }

  function choose(t) {
    active = t;
    goal.style.backgroundColor = toCss(t.target);
    goalLabel.textContent = `الهدف: ${t.name}`;
    hintSlot.replaceChildren(el('div', { class: 'actions' }, [checkBtn, hintParts[t.id].button]), hintParts[t.id].list);
    fb.clear();
    refreshChips();
  }

  const checkBtn = el('button', {
    type: 'button', class: 'primary', text: 'تحقّق',
    onclick: () => {
      const res = gradeItem(active, mixer.get());
      evidence.practice[active.id] = recordAttempt(evidence.practice[active.id], res);
      if (res.correct) {
        fb.show('ok', active.success);
        noteBox.hidden = false;
      } else {
        fb.show('try', 'قريب! قارن لونك بالهدف وعدّل الأرقام. يجب أن يكون كل رقم قريبًا من الهدف (±5).');
      }
      refreshChips();
      emit();
    },
  });

  choose(active);

  return {
    node: el('div', { class: 'screen-body' }, [
      guide(screen.dialogue),
      el('div', { class: 'chips', role: 'group', 'aria-label': 'اختر اللون الهدف' }, chips.map((c) => c.btn)),
      el('div', { class: 'mixer' }, [
        el('div', { class: 'pair' }, [
          el('figure', {}, [mine, el('figcaption', { text: 'لونك' })]),
          el('figure', {}, [goal, el('figcaption', {}, [goalLabel])]),
        ]),
        mixer.node,
      ]),
      hintSlot,
      fb.node,
      noteBox,
    ]),
  };
}
