// Screen 4 — Resolution Challenge: the same picture at 4, 8, 16, 32, 64 pixels wide, each made from the original.
import { downsampleBox, gradeItem, pixelCount, recordAttempt } from '../pixel-lab.js';
import { choiceOptions, el, feedbackLine, guide, nextId } from './common.js';

export function createResolutionScreen({ lesson, screen, source, evidence, emit, adapter }) {
  const { levels, item, explain } = lesson.resolution;
  const versions = levels.map((s) => downsampleBox(source.image, s)); // every level from the original
  let index = Math.max(0, levels.indexOf(adapter?.resolution));

  const view = el('canvas', { class: 'res-view', role: 'img' });
  const label = el('p', { class: 'res-label', 'aria-live': 'polite' });
  const dots = el('div', { class: 'res-dots', 'aria-hidden': 'true' },
    levels.map(() => el('span')));

  function draw() {
    const v = versions[index];
    const tiny = document.createElement('canvas');
    tiny.width = v.width; tiny.height = v.height;
    tiny.getContext('2d').putImageData(new ImageData(v.data, v.width, v.height), 0, 0);
    const dpr = window.devicePixelRatio || 1;
    const css = view.clientWidth || 256;
    view.width = Math.round(css * dpr);
    view.height = Math.round(css * dpr);
    const ctx = view.getContext('2d');
    ctx.imageSmoothingEnabled = false; // nearest-neighbour: we never invent detail
    ctx.drawImage(tiny, 0, 0, view.width, view.height);
    const n = pixelCount(v.width);
    label.textContent = `${v.width} × ${v.height} = ${n.toLocaleString('en')} بكسلًا`;
    view.setAttribute('aria-label', `صورة مصغّرة بدقّة ${v.width} × ${v.height}`);
    [...dots.children].forEach((d, i) => d.classList.toggle('on', i <= index));
    less.disabled = index === 0;
    more.disabled = index === levels.length - 1;
  }

  const more = el('button', {
    type: 'button', class: 'primary', text: 'زِد البكسلات',
    onclick: () => { index = Math.min(levels.length - 1, index + 1); draw(); },
  });
  const less = el('button', {
    type: 'button', class: 'secondary', text: 'قلّل البكسلات',
    onclick: () => { index = Math.max(0, index - 1); draw(); },
  });

  const qId = nextId('res');
  const options = choiceOptions(item.options, qId);
  const fb = feedbackLine();
  const explainBox = el('p', { class: 'note', text: explain, hidden: !evidence.practice[item.id]?.correct });
  const check = el('button', {
    type: 'button', class: 'primary', text: 'تحقّق من تخميني',
    onclick: async () => {
      const choice = options.get();
      if (!choice) { fb.show('info', 'اختر إجابة أولًا.'); return; }
      const size = levels[index];
      check.disabled = true;
      let res;
      try { res = adapter ? await adapter.answer(item.id, choice, size) : gradeItem(item, choice); }
      catch (error) { fb.show('try', error.message); return; }
      finally { check.disabled = false; }
      if (res.reason === 'no-answer') { fb.show('info', 'اختر إجابة أولًا.'); return; }
      const prev = evidence.practice[item.id];
      const firstCorrect = res.correct && !prev?.correct;
      evidence.practice[item.id] = recordAttempt(prev, {
        ...res, extra: firstCorrect ? { correctAtSize: size } : {},
      });
      fb.show(res.correct ? 'ok' : 'try', adapter ? res.feedback : res.correct ? item.feedback.correct : item.feedback.incorrect);
      if (res.correct) explainBox.hidden = false;
      emit();
    },
  });

  const observer = new ResizeObserver(draw);
  observer.observe(view);
  draw();

  return {
    node: el('div', { class: 'screen-body' }, [
      guide(screen.dialogue),
      el('div', { class: 'res' }, [
        el('div', { class: 'res-col' }, [view, label, dots, el('div', { class: 'actions' }, [more, less])]),
        el('section', { class: 'question res-q' }, [
          el('h3', { id: qId, text: item.prompt }),
          options.node,
          el('div', { class: 'actions' }, [check]),
          fb.node,
          explainBox,
        ]),
      ]),
    ]),
    onShow: draw,
    cleanup: () => observer.disconnect(),
  };
}
