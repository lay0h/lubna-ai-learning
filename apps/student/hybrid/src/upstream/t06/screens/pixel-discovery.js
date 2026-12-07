// Screen 2 — Pixel Discovery: zoom 1×–8×, grid when zoomed, pick a pixel by touch, mouse or keyboard.
import { getPixel, pointerToPixel, toHex, zoomWindow } from '../pixel-lab.js';
import { el, guide, rgbText, swatch } from './common.js';

export function createPixelDiscoveryScreen({ lesson, screen, source }) {
  const size = source.canvas.width;
  const levels = lesson.pixelDiscovery.zoomLevels;
  let zoom = levels[1] ?? levels[0];
  let selected = { x: Math.floor(size / 2), y: Math.floor(size * 0.4) };
  let win = zoomWindow(size, zoom, selected);

  const infoId = 'pd-info';
  const view = el('canvas', {
    class: 'zoom-view', tabindex: '0', role: 'application',
    'aria-roledescription': 'صورة قابلة للتكبير',
    'aria-label': 'الصورة المكبّرة. استخدم الأسهم لاختيار بكسل، و + أو − للتكبير.',
    'aria-describedby': infoId,
  });

  const info = el('div', { class: 'pixel-info', id: infoId, 'aria-live': 'polite' });

  const zoomButtons = levels.map((z) => el('button', {
    type: 'button', class: 'seg', dir: 'ltr', text: `${z}×`, 'aria-pressed': String(z === zoom),
    onclick: () => setZoom(z),
  }));

  function setZoom(z) {
    zoom = z;
    zoomButtons.forEach((b, i) => b.setAttribute('aria-pressed', String(levels[i] === z)));
    draw();
  }

  function select(p) {
    selected = p;
    draw();
    const c = getPixel(source.image, p.x, p.y); // read from the original image, not the zoomed view
    info.replaceChildren(
      swatch(c, true),
      el('div', {}, [
        el('p', { class: 'pos', text: `العمود ${p.x + 1}، الصف ${p.y + 1}` }),
        el('p', { class: 'vals', dir: 'ltr', text: `${rgbText(c)}  (${toHex(c)})` }),
      ]),
    );
  }

  function draw() {
    const dpr = window.devicePixelRatio || 1;
    const css = view.clientWidth || 384;
    view.width = Math.round(css * dpr);
    view.height = Math.round(css * dpr);
    win = zoomWindow(size, zoom, selected);
    const ctx = view.getContext('2d');
    ctx.imageSmoothingEnabled = false; // show real square pixels
    ctx.drawImage(source.canvas, win.x, win.y, win.size, win.size, 0, 0, view.width, view.height);

    const cell = view.width / win.size;
    if (cell / dpr >= 8) { // grid only when pixels are big enough to see
      ctx.strokeStyle = 'rgba(255,255,255,.35)';
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (let i = 1; i < win.size; i++) {
        const p = Math.round(i * cell) + 0.5;
        ctx.moveTo(p, 0); ctx.lineTo(p, view.height);
        ctx.moveTo(0, p); ctx.lineTo(view.width, p);
      }
      ctx.stroke();
    }
    const sx = (selected.x - win.x) * cell;
    const sy = (selected.y - win.y) * cell;
    const m = Math.max(cell, 6 * dpr); // keep the marker visible at 1×
    const ox = sx + cell / 2 - m / 2;
    const oy = sy + cell / 2 - m / 2;
    ctx.lineWidth = 3 * dpr; ctx.strokeStyle = '#111'; ctx.strokeRect(ox, oy, m, m);
    ctx.lineWidth = 1.5 * dpr; ctx.strokeStyle = '#ffd400'; ctx.strokeRect(ox, oy, m, m);
  }

  const pick = (e) => select(pointerToPixel(e, view.getBoundingClientRect(), win, size));
  view.addEventListener('pointerdown', (e) => { view.focus(); view.setPointerCapture?.(e.pointerId); pick(e); });
  view.addEventListener('pointermove', (e) => { if (e.buttons) pick(e); });
  view.addEventListener('keydown', (e) => {
    // Image coordinates are not mirrored: right arrow = next column to the right.
    const moves = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] };
    if (moves[e.key]) {
      e.preventDefault();
      const [dx, dy] = moves[e.key];
      const clamp = (v) => Math.min(size - 1, Math.max(0, v));
      select({ x: clamp(selected.x + dx), y: clamp(selected.y + dy) });
    } else if (e.key === '+' || e.key === '=') {
      e.preventDefault(); setZoom(levels[Math.min(levels.length - 1, levels.indexOf(zoom) + 1)]);
    } else if (e.key === '-') {
      e.preventDefault(); setZoom(levels[Math.max(0, levels.indexOf(zoom) - 1)]);
    }
  });
  const observer = new ResizeObserver(draw);
  observer.observe(view);
  select(selected);

  return {
    node: el('div', { class: 'screen-body' }, [
      guide(screen.dialogue),
      el('div', { class: 'discover' }, [
        el('div', { class: 'zoom-col' }, [
          el('div', { class: 'seg-group', role: 'group', 'aria-label': 'التكبير' }, [
            el('span', { class: 'seg-label', text: 'التكبير:' }), ...zoomButtons,
          ]),
          view,
        ]),
        el('div', { class: 'info-col' }, [
          el('h3', { text: 'البكسل المختار' }),
          info,
          el('p', { class: 'muted', text: `الصورة كلها ${size} × ${size} = ${(size * size).toLocaleString('en')} بكسلًا.` }),
        ]),
      ]),
    ]),
    onShow: draw,
    cleanup: () => observer.disconnect(),
  };
}
