// Screen 3 — Colour Lab: mix light with three sliders to match yellow, cyan and white (±5 per channel).
import { gradeItem, recordAttempt, toCss } from '../pixel-lab.js';
import { el, feedbackLine, guide, hintButton, rgbControls } from './common.js';

export function createColourLabScreen({ lesson, screen, evidence, emit, adapter }) {
  const { targets, note } = lesson.colourLab;
  let active = targets[0];

  const mine = el('span', { class: 'swatch huge', 'aria-hidden': 'true' });
  const goal = el('span', { class: 'swatch huge', 'aria-hidden': 'true' });
  const goalLabel = el('span');
  const mixer = rgbControls({ r: 0, g: 0, b: 0 }, (c) => { mine.style.backgroundColor = toCss(c); }, 'cl');
  mine.style.backgroundColor = toCss(mixer.get());
  const fb = feedbackLine();
  const noteBox = el('p', {
    class: 'note', html: note,
    hidden: !targets.some(target => evidence.practice[target.id]?.correct),
  });

  // One hint list per target so switching keeps what was already shown.
  const hintParts = Object.fromEntries(targets.map((t) => [t.id, hintButton(
    adapter ? Array(t.hintCount).fill(null) : t.hints, () => {
    const s = evidence.practice[t.id] ?? {};
    evidence.practice[t.id] = { ...s, hintsUsed: (s.hintsUsed ?? 0) + 1 };
    emit();
  }, adapter ? {
    initial: evidence.practice[t.id]?.hints ?? [],
    reveal: () => adapter.hint(t.id),
    onError: error => fb.show('try', error.message),
  } : undefined)]));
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
    if (adapter && evidence.practice[t.id]?.lastAnswer) {
      mixer.set(evidence.practice[t.id].lastAnswer);
      mine.style.backgroundColor = toCss(mixer.get());
    }
    goal.style.backgroundColor = toCss(t.target);
    goalLabel.textContent = `الهدف: ${t.name}`;
    hintSlot.replaceChildren(el('div', { class: 'actions' }, [checkBtn, hintParts[t.id].button]), hintParts[t.id].list);
    fb.clear();
    refreshChips();
  }

  const checkBtn = el('button', {
    type: 'button', class: 'primary', text: 'تحقّق',
    onclick: async () => {
      const target = active;
      const choice = mixer.get();
      checkBtn.disabled = true;
      let res;
      try {
        res = adapter ? await adapter.answer(target.id, choice) : gradeItem(target, choice);
      } catch (error) {
        if (target === active) fb.show('try', error.message);
        return;
      } finally {
        checkBtn.disabled = false;
      }
      evidence.practice[target.id] = recordAttempt(evidence.practice[target.id], res);
      refreshChips();
      emit();
      if (target !== active) return;
      if (res.correct) {
        fb.show('ok', adapter ? res.feedback : target.success);
        noteBox.hidden = false;
      } else {
        fb.show('try', adapter ? res.feedback : 'قريب! قارن لونك بالهدف وعدّل الأرقام. يجب أن يكون كل رقم قريبًا من الهدف (±5).');
      }
    },
  });

  choose(targets.find(target => target.id === adapter?.activeItem) ?? active);

  return {
    node: el('div', { class: 'screen-body' }, [
      guide(screen.dialogue, Boolean(adapter)),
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
