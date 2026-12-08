// Screen 4 — Resolution Challenge: the same picture at 4, 8, 16, 32, 64 pixels wide, each made from the original.
import { downsampleBox, pixelCount } from '../pixel-lab.js';
import { el } from './common.js';

export function createResolutionExplorer({ levels, source }) {
  const versions = levels.map((s) => downsampleBox(source.image, s)); // every level from the original
  let index = 0;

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
    less.setAttribute('aria-disabled', String(index === 0));
    more.setAttribute('aria-disabled', String(index === levels.length - 1));
  }

  const more = el('button', {
    type: 'button', class: 'primary', text: 'زِد البكسلات',
    onclick: () => { index = Math.min(levels.length - 1, index + 1); draw(); },
  });
  const less = el('button', {
    type: 'button', class: 'secondary', text: 'قلّل البكسلات',
    onclick: () => { index = Math.max(0, index - 1); draw(); },
  });

  const controls = el('div', { class: 'seg-group' }, [more, less]);
  const node = el('div', { class: 'resolution-explorer', role: 'group', 'aria-label': 'جرّب دقّة الصورة' }, [
    el('p', { text: 'زِد البكسلات لترى كيف تظهر التفاصيل في الصورة نفسها.' }),
    view, label, dots, controls,
  ]);
  const observer = new ResizeObserver(draw);
  observer.observe(view);
  draw();
  return { node, dispose: () => observer.disconnect() };
}
