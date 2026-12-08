// Screen 1 — Through AI Eyes: the picture next to the real RGB numbers of a small part of it.
import { getBlock } from '../pixel-lab.js';
import { choiceOptions, el, feedbackLine, guide, nextId, rgbText } from './common.js';

export function createThroughEyesScreen({ lesson, screen, source, evidence, adapter, showQuestion = true }) {
  const { block, question } = lesson.throughEyes;
  const cells = getBlock(source.image, block.x, block.y, block.w, block.h); // numbers come from the image itself

  const view = el('canvas', { class: 'photo', role: 'img', 'aria-label': lesson.image.alt });
  const draw = () => {
    const dpr = window.devicePixelRatio || 1;
    const css = view.clientWidth || 288;
    view.width = Math.round(css * dpr);
    view.height = Math.round(css * dpr);
    const ctx = view.getContext('2d');
    ctx.imageSmoothingEnabled = true; // looks like a normal photo here
    ctx.drawImage(source.canvas, 0, 0, view.width, view.height);
    const k = view.width / source.canvas.width;
    const pad = 3 * dpr;
    ctx.lineWidth = 3 * dpr;
    ctx.strokeStyle = '#111';
    ctx.strokeRect(block.x * k - pad, block.y * k - pad, block.w * k + 2 * pad, block.h * k + 2 * pad);
    ctx.lineWidth = 1.5 * dpr;
    ctx.strokeStyle = '#ffd400';
    ctx.strokeRect(block.x * k - pad, block.y * k - pad, block.w * k + 2 * pad, block.h * k + 2 * pad);
  };
  const observer = new ResizeObserver(draw);
  observer.observe(view);

  const table = el('div', {
    class: 'num-table', role: 'table', dir: 'ltr',
    'aria-label': `أرقام ${block.w * block.h} بكسلات من المربع المحدَّد`,
    style: `--cols:${block.w}`,
  }, cells.map((row, r) => el('div', { role: 'row', class: 'num-row' }, row.map((c, i) => {
    const light = 0.299 * c.r + 0.587 * c.g + 0.114 * c.b > 140;
    const cell = el('div', {
      role: 'cell', class: `num-cell ${light ? 'on-light' : 'on-dark'}`,
      'aria-label': `صف ${r + 1}، عمود ${i + 1}: ${rgbText(c)}`,
    }, [el('span', { text: `R ${c.r}` }), el('span', { text: `G ${c.g}` }), el('span', { text: `B ${c.b}` })]);
    cell.style.backgroundColor = `rgb(${c.r},${c.g},${c.b})`;
    return cell;
  }))));

  const qId = nextId('warmup');
  const options = choiceOptions(question.options, qId);
  const fb = feedbackLine();
  const send = el('button', {
    type: 'button', class: 'primary', text: 'أرسل رأيي',
    onclick: async () => {
      const answer = options.get();
      if (!answer) { fb.show('info', 'اختر إجابة أولًا.'); return; }
      if (adapter) {
        send.disabled = true;
        try { await adapter.answer(question.id, answer); }
        catch (error) { fb.show('try', error.message); return; }
        finally { send.disabled = false; }
      }
      evidence.warmup = { itemId: question.id, answer, scored: false };
      fb.show('info', question.response);
    },
  });

  return {
    node: el('div', { class: 'screen-body' }, [
      guide(screen.dialogue),
      el('div', { class: 'eyes-row' }, [
        el('figure', { class: 'eyes-fig' }, [view, el('figcaption', { text: 'ما تراه أنت' })]),
        el('div', { class: 'eyes-arrow', 'aria-hidden': 'true', text: '←' }),
        el('figure', { class: 'eyes-fig' }, [table, el('figcaption', { text: 'ما يقرؤه الحاسوب من المربع المحدَّد' })]),
      ]),
      showQuestion && el('section', { class: 'question' }, [
        el('h3', { id: qId, text: question.prompt }),
        options.node,
        el('div', { class: 'actions' }, [send]),
        fb.node,
      ]),
    ]),
    onShow: draw,
    cleanup: () => observer.disconnect(),
  };
}
