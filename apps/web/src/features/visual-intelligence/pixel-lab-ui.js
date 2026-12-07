// T06 / Lesson 01 "How AI Sees": five screens with a simple stepper.
// Usage: mountPixelLab(document.getElementById('app'), { lesson, onResult })
// The result is sent through onResult and a window "lubna:activity-result" event,
// so the T03 lesson shell can listen without depending on this file's internals.

import { createRocketCanvas } from './sample-image.js';
import { el } from './screens/common.js';
import { createThroughEyesScreen } from './screens/through-eyes.js';
import { createPixelDiscoveryScreen } from './screens/pixel-discovery.js';
import { createColourLabScreen } from './screens/colour-lab.js';
import { createResolutionScreen } from './screens/resolution.js';
import { createSkillUnlockedScreen } from './screens/skill-unlocked.js';

const FACTORIES = {
  'through-eyes': createThroughEyesScreen,
  'pixel-discovery': createPixelDiscoveryScreen,
  'colour-lab': createColourLabScreen,
  resolution: createResolutionScreen,
  'skill-unlocked': createSkillUnlockedScreen,
};

export function mountPixelLab(root, { lesson, onResult, image } = {}) {
  if (!lesson) throw new Error('mountPixelLab needs a lesson');
  root.replaceChildren();
  root.classList.add('pixel-lab');
  root.setAttribute('dir', 'rtl');
  root.setAttribute('lang', 'ar');

  // One opaque source canvas; every number on every screen is read from it.
  const canvas = image ?? createRocketCanvas();
  const imageData = canvas.getContext('2d', { willReadFrequently: true })
    .getImageData(0, 0, canvas.width, canvas.height);
  const source = { canvas, image: imageData };

  const evidence = { practice: {}, assessment: {}, warmup: null };
  const emit = () => root.dispatchEvent(new CustomEvent('pixel-lab:change'));

  const screens = lesson.screens.map((screen) => {
    const make = FACTORIES[screen.id];
    if (!make) throw new Error(`No screen for ${screen.id}`);
    const built = make({ lesson, screen, source, evidence, emit, onResult });
    const headingId = `scr-${screen.id}`;
    const section = el('section', { class: 'screen', 'aria-labelledby': headingId, hidden: true }, [
      el('h2', { id: headingId, tabindex: '-1', text: screen.title }),
      built.node,
    ]);
    return { ...screen, ...built, section, headingId };
  });

  let current = 0;
  const stepButtons = screens.map((s, i) => el('li', {}, [el('button', {
    type: 'button', class: 'step',
    onclick: () => show(i),
  }, [el('span', { class: 'step-num', text: String(i + 1) }), el('span', { class: 'step-name', text: s.title })])]));

  const back = el('button', { type: 'button', class: 'secondary', text: 'السابق', onclick: () => show(current - 1) });
  const next = el('button', { type: 'button', class: 'primary', text: 'التالي', onclick: () => show(current + 1) });

  function show(i, focus = true) {
    if (i < 0 || i >= screens.length) return;
    screens[current].section.hidden = true;
    current = i;
    const s = screens[i];
    s.section.hidden = false;
    stepButtons.forEach((li, k) => {
      const b = li.firstChild;
      if (k === i) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current');
    });
    back.disabled = i === 0;
    next.hidden = i === screens.length - 1;
    s.onShow?.();
    if (focus) document.getElementById(s.headingId)?.focus();
  }

  root.append(
    el('header', { class: 'lab-header' }, [
      el('p', { class: 'eyebrow', text: 'الذكاء البصري · الصف الرابع · الدرس 1' }),
      el('h1', { text: lesson.title }),
      el('nav', { 'aria-label': 'شاشات الدرس' }, [el('ol', { class: 'steps' }, stepButtons)]),
    ]),
    ...screens.map((s) => s.section),
    el('div', { class: 'pager' }, [back, next]),
  );
  show(0, false);

  return { evidence, show };
}
