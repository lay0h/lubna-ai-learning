// T17 — Student progress and final mission: browser UI (prototype; T03 may re-skin it inside its shell).
// Usage: mountProgressMission(root, { catalog, mission, estimates, storage, missionStorage, demo, onResult })
// - Records come from `lubna:activity-result` events (T02, T06, T09, T11, T12, the mission) and are kept on
//   this device. In the app, T03's API should be the source; pass its results through `storage`.
// - `demo` ({ results, estimates }) shows labelled sample data, never saved to the record.

import { achievements, addRecord, recordsFrom, summarize } from './progress.js';
import {
  buildMissionResult, buildPoster, emptyMissionProgress, gradeMissionItem, missionStatus, parseMissionProgress,
  recordMissionAttempt, resumeStep, stepSolved,
} from './mission.js';

const RECORDS_KEY = 'lubna.outcomes';
const MISSION_KEY = 'lubna.final-mission.progress';

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === 'class') node.className = v;
    else if (k === 'html') node.innerHTML = v; // authored content only
    else if (k === 'text') node.textContent = v;
    else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? '' : v);
  }
  for (const c of [].concat(children)) if (c != null && c !== false) node.append(c);
  return node;
}

function localStore(key) {
  return {
    get() { try { return window.localStorage.getItem(key); } catch { return null; } },
    set(v) { try { window.localStorage.setItem(key, v); } catch { /* kept for this visit only */ } },
  };
}

const pct = (a, b) => (b ? Math.round((a / b) * 100) : 0);

export function mountProgressMission(root, {
  catalog, mission, estimates = {}, demo = null, onResult,
  storage = localStore(RECORDS_KEY), missionStorage = localStore(MISSION_KEY),
} = {}) {
  root.classList.add('progress-mission');
  root.setAttribute('dir', 'rtl');
  root.setAttribute('lang', 'ar');

  const loadRecords = () => { try { return recordsFrom(JSON.parse(storage.get() ?? '[]')); } catch { return []; } };
  let records = loadRecords();
  let showingDemo = false;
  let missionProgress = parseMissionProgress(missionStorage.get(), mission);
  const saveRecords = () => storage.set(JSON.stringify(records));
  const saveMission = () => missionStorage.set(JSON.stringify(missionProgress));
  const setView = (...nodes) => root.replaceChildren(...nodes.filter((n) => n != null && n !== false));

  // Collect results from every activity on this origin.
  window.addEventListener('lubna:activity-result', (e) => {
    records = addRecord(records, e.detail);
    saveRecords();
  });

  // ---------- Progress ----------

  function renderProgress() {
    const recs = showingDemo ? recordsFrom(demo.results) : records;
    const est = showingDemo ? demo.estimates ?? {} : estimates;
    const s = summarize(catalog, recs, est);
    const badges = achievements(catalog, s);
    const missionDone = s.mission?.completed;

    const worldCard = (w) => el('details', { class: 'world', open: w.started > 0 }, [
      el('summary', {}, [
        el('span', { class: 'world-title', text: w.title }),
        el('span', { class: 'world-nums', text: w.started ? `أكملت ${w.completed} من ${w.total} · أتقنت ${w.mastered}` : 'لم تبدأ بعد' }),
        el('span', { class: 'bar', role: 'img', 'aria-label': `أكملت ${w.completed} من ${w.total}` }, [
          el('span', { class: 'bar-fill', style: `width:${pct(w.completed, w.total)}%` }),
        ]),
      ]),
      el('ul', { class: 'lessons' }, w.lessons.map((l) => el('li', { class: `lesson ${l.status}` }, [
        el('span', { class: 'lesson-title', text: l.title }),
        el('span', { class: 'chips' }, [
          el('span', { class: `chip ${l.status}`, text: { 'not-started': 'لم تبدأ', 'in-progress': 'بدأت', completed: '✓ أكملت' }[l.status] }),
          l.mastered ? el('span', { class: 'chip mastered', text: '★ أتقنت' }) : null,
        ]),
        l.compare ? el('span', { class: 'compare', text: `أول محاولة ${l.compare.firstTry}/${l.compare.total} ← الآن ${l.compare.now}/${l.compare.total}` }) : null,
        ...l.growth.filter((g) => g.revisions > 1).map((g) => el('span', { class: 'compare', text: `أمرك: ${g.first}/4 ← ${g.last}/4` })),
        ...l.skills.map((k) => el('span', { class: 'estimate', text: `تقدير المحرك التكيّفي: ${Math.round(k.probability * 100)}٪ (من ${k.observations} أسئلة مستقلة)` })),
      ]))),
    ]);

    setView(
      el('h1', { tabindex: '-1', text: 'تقدّمي' }),
      showingDemo ? el('p', { class: 'demo-banner', role: 'note' }, [
        'هذه بيانات تجريبية لعرض الصفحة فقط، وليست نتائجك. ',
        el('button', { type: 'button', class: 'link', text: 'ارجع إلى سجلّي', onclick: () => { showingDemo = false; renderProgress(); } }),
      ]) : null,
      s.hasAnyRecord ? el('p', { class: 'overall' }, [
        el('b', { text: `أكملت ${s.completed} من ${s.total} درسًا` }), ` · أتقنت ${s.mastered}`,
      ]) : el('div', { class: 'empty' }, [
        el('p', { text: 'لا توجد نتائج مسجّلة بعد. ابدأ أي درس، وستظهر نتائجك هنا.' }),
        demo ? el('button', { type: 'button', class: 'secondary', text: 'اعرض مثالًا (بيانات تجريبية)', onclick: () => { showingDemo = true; renderProgress(); } }) : null,
      ]),
      el('p', { class: 'legend', text: '✓ أكملت = أجبت عن كل الأسئلة. ★ أتقنت = وصلت إلى درجة الإتقان.' }),
      el('section', { class: 'worlds', 'aria-label': 'العوالم' }, s.worlds.map(worldCard)),
      el('section', { class: 'badges-wrap', 'aria-labelledby': 'badges-h' }, [
        el('h2', { id: 'badges-h', text: 'إنجازاتي' }),
        el('ul', { class: 'badges' }, badges.map((b) => el('li', { class: `badge ${b.earned ? 'earned' : 'locked'}` }, [
          el('span', { class: 'badge-icon', 'aria-hidden': 'true', text: b.earned ? '★' : '☆' }),
          el('span', { class: 'badge-title', text: b.title }),
          el('span', { class: 'badge-how', text: b.earned ? 'حصلت عليها' : b.how }),
        ]))),
      ]),
      el('section', { class: 'mission-card' }, [
        el('h2', { text: mission.title }),
        el('p', { text: mission.intro }),
        el('button', {
          type: 'button', class: 'primary',
          text: missionDone || resumeStep(mission, missionProgress) === null ? 'شاهد ملصقك'
            : Object.keys(missionProgress.items).length ? 'أكمل المهمة' : 'ابدأ المهمة',
          onclick: () => renderMission(),
        }),
      ]),
    );
    root.querySelector('h1').focus();
  }

  // ---------- Final mission ----------

  function renderMission(stepIndex, after = null) {
    const k = stepIndex ?? resumeStep(mission, missionProgress);
    if (k === null) { renderPoster(); return; }
    const step = mission.steps[k];
    const world = catalog.worlds.find((w) => w.id === step.world);
    const fb = el('p', { class: 'feedback', role: 'status', 'aria-live': 'polite' });

    const itemBlock = (it) => {
      const s = missionProgress.items[it.id];
      const options = it.options ?? step.verdicts;
      const ok = s?.lastAnswer != null && gradeMissionItem(mission, it.id, s.lastAnswer).correct;
      return el('div', { class: 'item' }, [
        el('p', { class: 'ask', id: `q-${it.id.replace(':', '-')}` }, step.verdicts ? [el('q', { text: it.prompt })] : [it.prompt]),
        el('div', { class: 'choices', role: 'group', 'aria-labelledby': `q-${it.id.replace(':', '-')}` }, options.map((o) => {
          const chosen = s?.lastAnswer === o.id;
          return el('button', {
            type: 'button', class: `choice${chosen ? (ok ? ' ok' : ' try') : ''}`, 'aria-pressed': String(chosen), 'data-id': o.id,
            onclick: () => {
              const res = gradeMissionItem(mission, it.id, o.id);
              missionProgress.items[it.id] = recordMissionAttempt(missionProgress.items[it.id], res);
              saveMission();
              renderMission(k, { message: res.correct ? it.feedback.ok : it.feedback.try, kind: res.correct ? 'ok' : 'try', focus: `[data-id="${o.id}"]` });
            },
          }, [
            o.rgb ? el('span', { class: 'swatch', style: `background:rgb(${o.rgb.join(',')})`, 'aria-hidden': 'true' }) : null,
            o.symbol ? el('span', { class: 'sym', 'aria-hidden': 'true', text: o.symbol }) : null,
            o.text,
          ]);
        })),
      ]);
    };

    const solved = stepSolved(step, missionProgress);
    setView(
      el('nav', { class: 'crumbs' }, [el('button', { type: 'button', class: 'link', text: '→ تقدّمي', onclick: renderProgress })]),
      el('h1', { text: mission.title }),
      el('ol', { class: 'steps', 'aria-label': 'خطوات المهمة' }, mission.steps.map((st, i) => el('li', {
        class: `${i === k ? 'current' : ''}${stepSolved(st, missionProgress) ? ' done' : ''}`, 'aria-current': i === k ? 'step' : null,
      }, [`${stepSolved(st, missionProgress) ? '✓ ' : ''}${st.title}`]))),
      el('section', { class: 'panel' }, [
        el('p', { class: 'step-world', text: `الخطوة ${k + 1} من ${mission.steps.length} · ${world.title}` }),
        el('h2', { tabindex: '-1', id: 'step-h', text: step.title }),
        el('p', { class: 'lead', text: step.lead }),
        step.card ? el('div', { class: 'reply' }, [
          el('p', { class: 'reply-who', text: 'المساعد الذكي:' }),
          el('p', { text: step.items.map((i) => i.prompt).join(' ') }),
          el('p', { class: 'example-label', text: mission.exampleLabel }),
        ]) : null,
        step.card ? el('article', { class: 'ev' }, [
          el('h3', { text: `بطاقة «${step.card.title}»` }),
          el('p', { text: step.card.text }),
          el('a', { class: 'ref', href: step.card.source.url, target: '_blank', rel: 'noopener noreferrer', text: 'المرجع (للمعلّم، بالإنجليزية)' }),
        ]) : null,
        ...step.items.map(itemBlock),
        fb,
        solved ? el('button', { type: 'button', class: 'primary next', text: k + 1 < mission.steps.length ? 'الخطوة التالية' : 'شاهد ملصقك', onclick: () => renderMission(k + 1 < mission.steps.length ? k + 1 : undefined) }) : null,
      ]),
    );
    if (after) {
      requestAnimationFrame(() => { fb.className = `feedback ${after.kind}`; fb.textContent = (after.kind === 'ok' ? '✓ ' : '↻ ') + after.message; });
      (root.querySelector(solved ? '.next' : after.focus) ?? root.querySelector('#step-h'))?.focus();
    } else {
      root.querySelector('#step-h').focus();
    }
  }

  function renderPoster() {
    const poster = buildPoster(mission, missionProgress);
    const st = missionStatus(mission, missionProgress);
    const msg = el('p', { class: 'summary', role: 'status', 'aria-live': 'polite' });
    setView(
      el('nav', { class: 'crumbs' }, [el('button', { type: 'button', class: 'link', text: '→ تقدّمي', onclick: renderProgress })]),
      el('h1', { tabindex: '-1', text: 'ملصقك' }),
      el('figure', { class: 'poster' }, [
        el('h2', { class: 'poster-title', style: `color:rgb(${poster.colour.join(',')})`, text: poster.heading }),
        el('div', { class: 'poster-art', 'aria-hidden': 'true', html: OCTOPUS_SVG }),
        el('ul', { class: 'poster-facts' }, poster.facts.map((f) => el('li', { text: f }))),
        el('figcaption', { class: 'poster-credit', text: poster.credit }),
      ]),
      el('div', { class: 'removed' }, [
        el('p', { class: 'removed-h', text: 'جمل حذفتها من رد المساعد:' }),
        el('ul', {}, poster.removed.map((r) => el('li', {}, [
          el('s', { text: r.text }), ` ${r.verdict === 'incorrect' ? '(خاطئة)' : '(غير مدعومة)'}`,
        ]))),
      ]),
      el('p', { class: 'done', text: mission.poster.done }),
      el('p', { class: 'overall', text: `نتيجتك في المهمة: ${st.correct} من ${st.total}` }),
      el('div', { class: 'finish' }, [
        el('button', {
          type: 'button', class: 'primary', text: 'أنهيت المهمة',
          onclick: () => {
            const result = buildMissionResult(mission, missionProgress);
            records = addRecord(records, result);
            saveRecords();
            onResult?.(result);
            window.dispatchEvent(new CustomEvent('lubna:activity-result', { detail: result }));
            msg.textContent = 'سُجّلت المهمة. شاهد إنجازاتك في صفحة «تقدّمي».';
          },
        }),
        el('button', { type: 'button', class: 'secondary', text: 'تقدّمي', onclick: () => { showingDemo = false; renderProgress(); } }),
        msg,
      ]),
    );
    root.querySelector('h1').focus();
  }

  renderProgress();
  return { getRecords: () => structuredClone(records) };
}

// A friendly octopus drawn by the team for the poster (decorative).
const OCTOPUS_SVG = `<svg viewBox="0 0 120 100" width="160" height="133" role="presentation">
  <g fill="#8b5cf6">
    <ellipse cx="60" cy="40" rx="30" ry="28"/>
    <path d="M34 55 q-10 20 -22 22 q12 4 26 -14z"/><path d="M44 62 q-6 22 -16 28 q14 0 22 -24z"/>
    <path d="M56 66 q-2 20 -8 30 q12 -4 14 -30z"/><path d="M64 66 q2 20 8 30 q4 -14 -2 -30z"/>
    <path d="M76 62 q6 22 16 28 q-2 -18 -10 -30z"/><path d="M86 55 q10 20 22 22 q-10 -8 -18 -26z"/>
  </g>
  <circle cx="50" cy="38" r="6" fill="#fff"/><circle cx="70" cy="38" r="6" fill="#fff"/>
  <circle cx="51" cy="39" r="3" fill="#1f2937"/><circle cx="71" cy="39" r="3" fill="#1f2937"/>
  <path d="M52 52 q8 6 16 0" stroke="#1f2937" stroke-width="2.5" fill="none" stroke-linecap="round"/>
</svg>`;
