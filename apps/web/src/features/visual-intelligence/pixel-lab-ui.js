// T06 — Visual Intelligence Foundations: browser UI.
// Usage: mountPixelLab(document.getElementById('app'), { lesson, onResult })
// Emits the activity result through onResult and a window "lubna:activity-result" event,
// so the T03 lesson shell can listen without depending on this file's internals.

import {
  CHANNEL_MAX,
  CHANNEL_MIN,
  buildActivityResult,
  gradeItem,
  gridFromPattern,
  gridSize,
  makeColor,
  setPixel,
  toCss,
  toHex,
} from './pixel-lab.js';

const CHANNELS = [
  { key: 'r', label: 'أحمر', cls: 'r' },
  { key: 'g', label: 'أخضر', cls: 'g' },
  { key: 'b', label: 'أزرق', cls: 'b' },
];

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === 'class') node.className = v;
    else if (k === 'html') node.innerHTML = v; // authored lesson content only
    else if (k === 'text') node.textContent = v;
    else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? '' : v);
  }
  for (const c of [].concat(children)) if (c) node.append(c);
  return node;
}

let uid = 0;
const nextId = (p) => `${p}-${++uid}`;

/** Three linked range + number inputs. Calls onChange({r,g,b}). */
function rgbControls(initial, onChange, { idPrefix }) {
  let color = makeColor(initial.r, initial.g, initial.b);
  const inputs = {};
  const rows = CHANNELS.map(({ key, label, cls }) => {
    const rangeId = nextId(`${idPrefix}-${key}`);
    const range = el('input', {
      type: 'range', id: rangeId, min: CHANNEL_MIN, max: CHANNEL_MAX, step: 1, value: color[key],
      class: `slider ${cls}`,
    });
    const number = el('input', {
      type: 'number', min: CHANNEL_MIN, max: CHANNEL_MAX, step: 1, value: color[key],
      class: 'num', 'aria-label': `${label} (رقم من 0 إلى 255)`, inputmode: 'numeric',
    });
    const update = (raw) => {
      color = makeColor(...CHANNELS.map((c) => (c.key === key ? raw : color[c.key])));
      range.value = color[key];
      if (document.activeElement !== number || number.value !== '') number.value = color[key];
      onChange(color);
    };
    range.addEventListener('input', () => update(range.value));
    number.addEventListener('input', () => { if (number.value !== '') update(number.value); });
    number.addEventListener('blur', () => { number.value = color[key]; });
    inputs[key] = { range, number };
    return el('div', { class: `channel ${cls}` }, [
      el('label', { for: rangeId, text: label }),
      range,
      number,
    ]);
  });
  return {
    node: el('div', { class: 'rgb-controls' }, rows),
    set(next) {
      color = makeColor(next.r, next.g, next.b);
      for (const { key } of CHANNELS) {
        inputs[key].range.value = color[key];
        inputs[key].number.value = color[key];
      }
    },
    get: () => color,
  };
}

export function mountPixelLab(root, { lesson, onResult } = {}) {
  if (!lesson) throw new Error('mountPixelLab needs a lesson');
  root.replaceChildren();
  root.classList.add('pixel-lab');
  root.setAttribute('dir', 'rtl');
  root.setAttribute('lang', 'ar');

  const original = gridFromPattern(lesson.example.pattern, lesson.example.palette);
  let grid = original;
  let selected = { row: 0, col: 0 };
  const { rows, cols } = gridSize(grid);

  // ---------- Intro (placeholder speech bubble until T04 companion is ready) ----------
  root.append(
    el('header', { class: 'lab-header' }, [el('h1', { text: lesson.title })]),
    el('section', { class: 'guide', 'aria-label': 'لبنى' }, [
      el('div', { class: 'guide-avatar', 'aria-hidden': 'true', text: 'ل' }),
      el('div', { class: 'guide-bubble' }, [
        el('p', { class: 'guide-name', text: 'لبنى' }),
        ...lesson.intro.map((p) => el('p', { html: p })),
      ]),
    ]),
  );

  // ---------- Part 1: pixel grid playground ----------
  const gridNode = el('div', {
    class: 'pixel-grid', role: 'grid', 'aria-label': `صورة من ${rows * cols} بكسلًا`,
    style: `--cols:${cols}`,
  });
  const cells = [];
  for (let r = 0; r < rows; r++) {
    const rowNode = el('div', { role: 'row', class: 'pixel-row' });
    cells[r] = [];
    for (let c = 0; c < cols; c++) {
      const btn = el('button', {
        type: 'button', class: 'pixel', role: 'gridcell', tabindex: '-1',
        onclick: () => select(r, c, true),
        onkeydown: (e) => onGridKey(e, r, c),
      });
      cells[r][c] = btn;
      rowNode.append(btn);
    }
    gridNode.append(rowNode);
  }

  const preview = el('canvas', {
    class: 'preview', width: cols, height: rows, 'aria-hidden': 'true',
  });
  const selectedLabel = el('p', { class: 'selected-label', 'aria-live': 'polite' });
  const swatch = el('div', { class: 'swatch big', 'aria-hidden': 'true' });
  const hex = el('code', { class: 'hex', dir: 'ltr' });
  const controls = rgbControls(grid[0][0], (color) => {
    grid = setPixel(grid, selected.row, selected.col, color);
    paintCell(selected.row, selected.col);
    paintPreview();
    showSelected();
  }, { idPrefix: 'lab' });

  const resetBtn = el('button', {
    type: 'button', class: 'secondary', text: 'أعد الصورة كما كانت',
    onclick: () => {
      grid = original;
      for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) paintCell(r, c);
      paintPreview();
      select(selected.row, selected.col, false);
    },
  });

  root.append(el('section', { class: 'card lab', 'aria-labelledby': 'lab-title' }, [
    el('h2', { id: 'lab-title', text: '1. المختبر: غيّر لون أي بكسل' }),
    el('p', { class: 'muted', text: 'اختر مربعًا من الصورة (بالفأرة أو بالأسهم)، ثم حرّك المزلاجات وشاهد ما يحدث.' }),
    el('div', { class: 'lab-body' }, [
      el('div', { class: 'grid-wrap' }, [
        gridNode,
        el('figure', { class: 'preview-wrap' }, [
          preview,
          el('figcaption', { text: 'نفس الصورة بحجمها الصغير' }),
        ]),
      ]),
      el('div', { class: 'panel' }, [
        selectedLabel,
        el('div', { class: 'swatch-row' }, [swatch, hex]),
        controls.node,
        resetBtn,
      ]),
    ]),
  ]));

  function paintCell(r, c) {
    const px = grid[r][c];
    const btn = cells[r][c];
    btn.style.backgroundColor = toCss(px);
    btn.setAttribute('aria-label',
      `صف ${r + 1}، عمود ${c + 1}: أحمر ${px.r}، أخضر ${px.g}، أزرق ${px.b}`);
  }
  function paintPreview() {
    const ctx = preview.getContext?.('2d');
    if (!ctx) return;
    const img = ctx.createImageData(cols, rows);
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      // Canvas is LTR; mirror columns so the preview matches the RTL grid.
      const i = (r * cols + (cols - 1 - c)) * 4;
      const { r: R, g: G, b: B } = grid[r][c];
      img.data.set([R, G, B, 255], i);
    }
    ctx.putImageData(img, 0, 0);
  }
  function showSelected() {
    const px = grid[selected.row][selected.col];
    selectedLabel.textContent = `البكسل المختار: صف ${selected.row + 1}، عمود ${selected.col + 1}`;
    swatch.style.backgroundColor = toCss(px);
    hex.textContent = `R ${px.r} · G ${px.g} · B ${px.b}  (${toHex(px)})`;
  }
  function select(r, c, focus) {
    cells[selected.row][selected.col].setAttribute('tabindex', '-1');
    cells[selected.row][selected.col].setAttribute('aria-selected', 'false');
    selected = { row: r, col: c };
    const btn = cells[r][c];
    btn.setAttribute('tabindex', '0');
    btn.setAttribute('aria-selected', 'true');
    if (focus) btn.focus();
    controls.set(grid[r][c]);
    showSelected();
  }
  function onGridKey(e, r, c) {
    // Root is RTL, so the right arrow moves toward column 1.
    const moves = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowRight: [0, -1], ArrowLeft: [0, 1] };
    let next;
    if (moves[e.key]) next = [r + moves[e.key][0], c + moves[e.key][1]];
    else if (e.key === 'Home') next = [r, 0];
    else if (e.key === 'End') next = [r, cols - 1];
    else return;
    e.preventDefault();
    const [nr, nc] = next;
    if (nr >= 0 && nr < rows && nc >= 0 && nc < cols) select(nr, nc, true);
  }

  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) paintCell(r, c);
  paintPreview();
  select(0, 0, false);

  // ---------- Part 2: understanding check ----------
  const states = {};
  const checkSection = el('section', { class: 'card check', 'aria-labelledby': 'check-title' }, [
    el('h2', { id: 'check-title', text: '2. تحقّق من فهمك' }),
  ]);

  lesson.check.items.forEach((item, index) => {
    states[item.id] = { attempts: 0, hintsUsed: 0, correct: false, lastAnswer: null };
    const feedback = el('p', { class: 'feedback', role: 'status', 'aria-live': 'polite' });
    const hintBox = el('ul', { class: 'hints' });
    const titleId = nextId('q');
    let getAnswer;
    let body;

    if (item.type === 'mix') {
      const mixSwatch = el('div', { class: 'swatch', 'aria-hidden': 'true' });
      const mix = rgbControls({ r: 0, g: 0, b: 0 }, (c) => { mixSwatch.style.backgroundColor = toCss(c); },
        { idPrefix: item.id });
      mixSwatch.style.backgroundColor = toCss(mix.get());
      getAnswer = () => mix.get();
      body = el('div', { class: 'mix' }, [
        el('div', { class: 'mix-swatches' }, [
          el('div', {}, [mixSwatch, el('span', { text: 'لونك' })]),
          el('div', {}, [
            el('div', { class: 'swatch', 'aria-hidden': 'true', style: `background:${toCss(item.target)}` }),
            el('span', { text: 'الهدف' }),
          ]),
        ]),
        mix.node,
      ]);
    } else {
      const name = nextId(item.id);
      body = el('fieldset', { class: 'options', 'aria-labelledby': titleId },
        item.options.map((o) => el('label', { class: 'option' }, [
          el('input', { type: 'radio', name, value: o.id }),
          el('span', { text: o.text }),
        ])));
      getAnswer = () => body.querySelector('input:checked')?.value ?? null;
    }

    const hintBtn = el('button', {
      type: 'button', class: 'secondary', text: 'أحتاج تلميحًا',
      onclick: () => {
        const s = states[item.id];
        if (s.hintsUsed >= item.hints.length) return;
        hintBox.append(el('li', { text: item.hints[s.hintsUsed] }));
        s.hintsUsed += 1;
        if (s.hintsUsed >= item.hints.length) hintBtn.disabled = true;
      },
    });
    const checkBtn = el('button', {
      type: 'button', class: 'primary', text: 'تحقّق',
      onclick: () => {
        const answer = getAnswer();
        const s = states[item.id];
        const res = gradeItem(item, answer);
        if (res.reason === 'no-answer') {
          feedback.textContent = 'اختر إجابة أولًا.';
          feedback.className = 'feedback info';
          return;
        }
        s.attempts += 1;
        s.lastAnswer = res.answer;
        s.correct = res.correct;
        feedback.textContent = res.correct ? item.feedback.correct : item.feedback.incorrect;
        feedback.className = `feedback ${res.correct ? 'ok' : 'try'}`;
        updateFinish();
      },
    });

    checkSection.append(el('article', { class: 'question' }, [
      el('h3', { id: titleId, html: `<span class="qnum">${index + 1}</span> ${item.prompt}` }),
      body,
      el('div', { class: 'actions' }, [checkBtn, hintBtn]),
      hintBox,
      feedback,
    ]));
  });

  const summary = el('div', { class: 'summary', role: 'status', 'aria-live': 'polite' });
  const devJson = el('pre', { dir: 'ltr' });
  const finishBtn = el('button', {
    type: 'button', class: 'primary', text: 'أنهيت النشاط', disabled: true,
    onclick: () => {
      const result = buildActivityResult(lesson, states);
      const { score, maxScore, meetsMastery } = result.outcome;
      summary.textContent = meetsMastery
        ? `أحسنت! أجبت ${score} من ${maxScore} إجابات صحيحة. أنت الآن تعرف كيف يرى الحاسوب الصور!`
        : `أجبت ${score} من ${maxScore}. لا بأس، جرّب الأسئلة مرة أخرى وستتقنها.`;
      devJson.textContent = JSON.stringify(result, null, 2);
      onResult?.(result);
      window.dispatchEvent(new CustomEvent('lubna:activity-result', { detail: result }));
    },
  });
  function updateFinish() {
    finishBtn.disabled = !lesson.check.items.every((i) => states[i.id].attempts > 0);
  }

  checkSection.append(el('div', { class: 'finish' }, [
    finishBtn,
    summary,
    el('details', { class: 'dev' }, [el('summary', { text: 'للمطوّرين: نتيجة النشاط (JSON)' }), devJson]),
  ]));
  root.append(checkSection);

  return { getGrid: () => grid, getStates: () => structuredClone(states) };
}
