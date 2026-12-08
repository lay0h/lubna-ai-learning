// Shared UI helpers for the Lesson 01 screens.
import { CHANNEL_MAX, CHANNEL_MIN, makeColor, toCss } from '../pixel-lab.js';

export const CHANNELS = [
  { key: 'r', label: 'أحمر' },
  { key: 'g', label: 'أخضر' },
  { key: 'b', label: 'أزرق' },
];

export function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === 'class') node.className = v;
    else if (k === 'html') node.innerHTML = v; // authored lesson content only, never user input
    else if (k === 'text') node.textContent = v;
    else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? '' : v);
  }
  for (const c of [].concat(children)) if (c != null && c !== false) node.append(c);
  return node;
}

let uid = 0;
export const nextId = (p) => `${p}-${++uid}`;

/** Lubna's speech bubble (placeholder until the T04 companion component exists). */
export function guide(lines, embedded = false) {
  if (!lines.length) return el('div', { class: 'guide', hidden: true });
  return el('div', { class: 'guide' }, [
    !embedded && el('div', { class: 'guide-avatar', 'aria-hidden': 'true', text: 'ل' }),
    el('div', { class: 'guide-bubble' }, [
      !embedded && el('p', { class: 'guide-name', text: 'لبنى' }),
      ...lines.map((l) => el('p', { html: l })),
    ]),
  ]);
}

export function swatch(color, big = false) {
  const s = el('span', { class: `swatch${big ? ' big' : ''}`, 'aria-hidden': 'true' });
  s.style.backgroundColor = toCss(color);
  return s;
}

/** "R 12 · G 200 · B 31" in a fixed left-to-right order. */
export function rgbText(c) {
  return `R ${c.r} · G ${c.g} · B ${c.b}`;
}

/** Three linked sliders + number inputs. onChange({r,g,b}) fires on every change. */
export function rgbControls(initial, onChange, idPrefix) {
  let color = makeColor(initial.r, initial.g, initial.b);
  const inputs = {};
  const rows = CHANNELS.map(({ key, label }) => {
    const rangeId = nextId(`${idPrefix}-${key}`);
    const range = el('input', {
      type: 'range', id: rangeId, min: CHANNEL_MIN, max: CHANNEL_MAX, step: 1, value: color[key],
      class: `slider ${key}`,
    });
    const number = el('input', {
      type: 'number', min: CHANNEL_MIN, max: CHANNEL_MAX, step: 1, value: color[key],
      class: 'num', 'aria-label': `${label}، رقم من 0 إلى 255`, inputmode: 'numeric',
    });
    const update = (raw) => {
      color = makeColor(...CHANNELS.map((c) => (c.key === key ? raw : color[c.key])));
      range.value = color[key];
      if (document.activeElement !== number) number.value = color[key];
      onChange(color);
    };
    range.addEventListener('input', () => update(range.value));
    number.addEventListener('input', () => { if (number.value !== '') update(number.value); });
    number.addEventListener('blur', () => { number.value = color[key]; });
    inputs[key] = { range, number };
    return el('div', { class: `channel ${key}` }, [el('label', { for: rangeId, text: label }), range, number]);
  });
  return {
    node: el('div', { class: 'rgb-controls' }, rows),
    get: () => color,
    set(next) {
      color = makeColor(next.r, next.g, next.b);
      for (const { key } of CHANNELS) {
        inputs[key].range.value = color[key];
        inputs[key].number.value = color[key];
      }
    },
  };
}

/** Radio-button options. Returns { node, get, clear }. */
export function choiceOptions(options, labelledBy) {
  const name = nextId('opt');
  const node = el('fieldset', { class: 'options', 'aria-labelledby': labelledBy },
    options.map((o) => el('label', { class: 'option' }, [
      el('input', { type: 'radio', name, value: o.id }),
      el('span', { text: o.text }),
    ])));
  return {
    node,
    get: () => node.querySelector('input:checked')?.value ?? null,
  };
}

/** A feedback line that never relies on colour alone: it starts with a ✓ or ↻ symbol. */
export function feedbackLine() {
  const p = el('p', { class: 'feedback', role: 'status', 'aria-live': 'polite' });
  return {
    node: p,
    show(kind, text) {
      const mark = kind === 'ok' ? '✓ ' : kind === 'try' ? '↻ ' : '';
      p.className = `feedback ${kind}`;
      p.textContent = mark + text;
    },
    clear() { p.className = 'feedback'; p.textContent = ''; },
  };
}

/** Hint button + list; calls onHint() each time a new hint is shown. */
export function hintButton(hints, onHint, { initial = [], reveal, onError } = {}) {
  const list = el('ul', { class: 'hints', 'aria-live': 'polite' }, initial.map(text => el('li', { text })));
  let shown = initial.length;
  const btn = el('button', {
    type: 'button', class: 'secondary', text: 'أحتاج تلميحًا', disabled: shown >= hints.length,
    onclick: async () => {
      if (shown >= hints.length) return;
      btn.disabled = true;
      try {
        const text = reveal ? await reveal() : hints[shown];
        list.append(el('li', { text }));
        shown += 1;
        onHint?.();
      } catch (error) {
        onError?.(error);
      } finally {
        btn.disabled = shown >= hints.length;
      }
    },
  });
  return { button: btn, list };
}
