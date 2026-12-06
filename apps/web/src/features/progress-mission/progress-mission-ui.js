// T17 — Student progress and final mission: browser UI (prototype; T03 may re-skin it inside its shell).
// Usage: mountProgressMission(root, { catalog, mission, checks, estimates, storage, missionStorage, demo, onResult })
// - Records come from `lubna:activity-result` events (T02, T06, T09, T11, T12, checks, the mission) and are
//   kept on this device. In the app, T03's API should be the source; pass its results through `storage`.
// - `demo` ({ results, estimates }) shows labelled sample data, never saved to the record.

import {
  achievements, addRecord, buildCheckResult, prePost, recordsFrom, summarize, unlockedAccessories,
} from './progress.js';
import {
  buildMissionResult, buildPoster, emptyMissionProgress, gradeMissionItem, missionReply, missionStatus,
  parseMissionProgress, recordMissionAttempt, resumeStep, stepSolved,
} from './mission.js';
import { MAX_LENGTH } from './prompt-check.js';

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
  catalog, mission, checks, estimates = {}, demo = null, onResult,
  storage = localStore(RECORDS_KEY), missionStorage = localStore(MISSION_KEY),
} = {}) {
  root.classList.add('progress-mission');
  root.setAttribute('dir', 'rtl');
  root.setAttribute('lang', 'ar');

  const loadRecords = () => { try { return recordsFrom(JSON.parse(storage.get() ?? '[]')); } catch { return []; } };
  let records = loadRecords();
  let showingDemo = false;
  let mp = parseMissionProgress(missionStorage.get(), mission);
  const saveRecords = () => storage.set(JSON.stringify(records));
  const saveMission = () => missionStorage.set(JSON.stringify(mp));
  const setView = (...nodes) => root.replaceChildren(...nodes.filter((n) => n != null && n !== false));
  const emit = (result) => {
    records = addRecord(records, result);
    saveRecords();
    onResult?.(result);
    window.dispatchEvent(new CustomEvent('lubna:activity-result', { detail: result }));
  };

  // Collect results from every activity on this origin.
  window.addEventListener('lubna:activity-result', (e) => { records = addRecord(records, e.detail); saveRecords(); });

  /** Feedback line that never relies on colour alone; text is set after render so screen readers announce it. */
  const feedback = () => {
    const p = el('p', { class: 'feedback', role: 'status', 'aria-live': 'polite' });
    p.show = (kind, text) => requestAnimationFrame(() => { p.className = `feedback ${kind}`; p.textContent = (kind === 'ok' ? '✓ ' : '↻ ') + text; });
    return p;
  };

  /** A button that asks for a second press instead of a browser dialog (dialogs are blocked in previews). */
  function confirmButton(label, confirmLabel, action, cls = 'link') {
    let armed = false;
    const btn = el('button', { type: 'button', class: cls, text: label });
    btn.addEventListener('click', () => {
      if (!armed) { armed = true; btn.textContent = confirmLabel; btn.classList.add('armed'); return; }
      action();
    });
    btn.addEventListener('blur', () => { armed = false; btn.textContent = label; btn.classList.remove('armed'); });
    return btn;
  }

  const restartMission = () => { mp = emptyMissionProgress(mission); saveMission(); renderMission(0); };

  // ---------- Progress ----------

  function renderProgress() {
    const recs = showingDemo ? recordsFrom(demo.results) : records;
    const s = summarize(catalog, recs, showingDemo ? demo.estimates ?? {} : estimates);
    const badges = achievements(catalog, s);
    const pp = prePost(checks, s, recs);
    const accessories = unlockedAccessories(badges);

    const checkLine = (w) => {
      const c = pp[w.id];
      if (!c) return null;
      const parts = [];
      if (c.pre) parts.push(`قبل: ${c.pre.score}/${c.pre.max}`);
      if (c.post) parts.push(`بعد: ${c.post.score}/${c.post.max}`);
      return el('div', { class: 'checks-line' }, [
        parts.length ? el('span', { class: 'prepost', text: parts.join(' ← ') }) : null,
        c.canTakePost && !showingDemo ? el('button', { type: 'button', class: 'mini', text: 'فحص بعد التعلّم (3 أسئلة)', onclick: () => renderCheck(w.id, 'post') }) : null,
      ]);
    };

    const worldCard = (w) => el('details', { class: 'world', open: w.started > 0 }, [
      el('summary', {}, [
        el('span', { class: 'world-title', text: w.title }),
        el('span', { class: 'world-nums', text: w.started ? `أكملت ${w.completed} من ${w.total} · أتقنت ${w.mastered}` : 'لم تبدأ بعد' }),
        el('span', { class: 'bar', role: 'img', 'aria-label': `أكملت ${w.completed} من ${w.total}` }, [
          el('span', { class: 'bar-fill', style: `width:${pct(w.completed, w.total)}%` }),
        ]),
      ]),
      checkLine(w),
      el('ul', { class: 'lessons' }, w.lessons.map((l) => el('li', { class: `lesson ${l.status}` }, [
        el('span', { class: 'lesson-title', text: l.title }),
        el('span', { class: 'chips' }, [
          el('span', { class: `chip ${l.status}`, text: { 'not-started': 'لم تبدأ', 'in-progress': 'بدأت', completed: '✓ أكملت' }[l.status] }),
          l.mastered ? el('span', { class: 'chip mastered', text: '★ أتقنت' }) : null,
        ]),
        l.compare ? el('span', { class: 'compare', text: `أول محاولة ${l.compare.firstTry}/${l.compare.total} ← الآن ${l.compare.now}/${l.compare.total}` }) : null,
        ...l.growth.filter((g) => g.revisions > 1).map((g) => el('span', { class: 'compare', text: `أمرك: ${g.first}/4 ← ${g.last}/4` })),
        ...l.skills.map((k) => el('span', { class: `estimate ${k.level.id}`, text: `المحرك التكيّفي: ${k.level.text}` })),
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
        el('p', { text: 'لا توجد نتائج مسجّلة بعد. ابدأ بفحص قصير قبل أي عالم، ثم ادخل الدروس.' }),
        demo ? el('button', { type: 'button', class: 'secondary', text: 'اعرض مثالًا (بيانات تجريبية)', onclick: () => { showingDemo = true; renderProgress(); } }) : null,
      ]),
      (() => {
        const open = showingDemo ? [] : s.worlds.filter((w) => pp[w.id]?.canTakePre);
        return open.length ? el('section', { class: 'pre-list', 'aria-labelledby': 'pre-h' }, [
          el('h2', { id: 'pre-h', text: 'قبل أن تبدأ عالمًا: فحص قصير' }),
          el('p', { class: 'legend', text: '3 أسئلة فقط. بعد التعلّم ستأخذ فحصًا مشابهًا لترى كم تعلّمت.' }),
          el('div', { class: 'pre-buttons' }, open.map((w) => el('button', { type: 'button', class: 'mini', text: w.title, onclick: () => renderCheck(w.id, 'pre') }))),
        ]) : null;
      })(),
      el('p', { class: 'legend', text: '✓ أكملت = أجبت عن كل الأسئلة. ★ أتقنت = وصلت إلى الإتقان.' }),
      el('section', { class: 'worlds', 'aria-label': 'العوالم' }, s.worlds.map(worldCard)),
      el('section', { class: 'badges-wrap', 'aria-labelledby': 'badges-h' }, [
        el('h2', { id: 'badges-h', text: 'إنجازاتي' }),
        accessories.length ? el('p', { class: 'accessories', text: `فتحت إكسسوارات للبنى: ${badges.filter((b) => b.earned).map((b) => b.accessoryName).join('، ')}` }) : null,
        el('ul', { class: 'badges' }, badges.map((b) => el('li', { class: `badge ${b.earned ? 'earned' : 'locked'}` }, [
          el('span', { class: 'badge-icon', 'aria-hidden': 'true', text: b.earned ? '★' : '☆' }),
          el('span', { class: 'badge-title', text: b.title }),
          el('span', { class: 'badge-how', text: b.earned ? `تفتح: ${b.accessoryName}` : b.how }),
        ]))),
      ]),
      !showingDemo && s.hasAnyRecord ? el('details', { class: 'testing' }, [
        el('summary', { text: 'للتجربة فقط' }),
        confirmButton('امسح كل نتائجي على هذا الجهاز', 'متأكد؟ اضغط مرة ثانية للمسح', () => {
          records = []; saveRecords(); mp = emptyMissionProgress(mission); saveMission(); renderProgress();
        }),
      ]) : null,
      el('section', { class: 'mission-card' }, [
        el('h2', { text: mission.title }),
        el('p', { text: mission.intro }),
        el('button', {
          type: 'button', class: 'primary',
          text: s.mission?.completed || resumeStep(mission, mp) === null ? 'شاهد ملصقك' : Object.keys(mp.items).length ? 'أكمل المهمة' : 'ابدأ المهمة',
          onclick: () => renderMission(),
        }),
      ]),
    );
    root.querySelector('h1').focus();
  }

  // ---------- Pre/post check ----------

  function renderCheck(worldId, form) {
    const world = catalog.worlds.find((w) => w.id === worldId);
    const qs = checks.worlds[worldId][form];
    const answers = {};
    const fb = feedback();
    const groups = qs.map((q, i) => el('fieldset', { class: 'check-q' }, [
      el('legend', { class: 'ask', text: `${i + 1}. ${q.prompt}` }),
      el('div', { class: 'choices' }, q.options.map((o) => el('label', { class: 'radio' }, [
        el('input', { type: 'radio', name: q.id, value: o.id, onchange: () => { answers[q.id] = o.id; } }), o.text,
      ]))),
    ]));
    setView(
      el('nav', { class: 'crumbs' }, [el('button', { type: 'button', class: 'link', text: '→ تقدّمي', onclick: renderProgress })]),
      el('h1', { tabindex: '-1', text: `${world.title}: ${form === 'pre' ? 'فحص قبل البدء' : 'فحص بعد التعلّم'}` }),
      el('p', { class: 'lead', text: form === 'pre' ? 'لا بأس إن لم تعرف الإجابة! هذا الفحص يساعدك لاحقًا لترى كم تعلّمت.' : 'لنرَ كم تعلّمت في هذا العالم.' }),
      el('section', { class: 'panel' }, [
        ...groups,
        el('button', {
          type: 'button', class: 'primary', text: 'أرسل إجاباتي',
          onclick: () => {
            if (qs.some((q) => !answers[q.id])) { fb.show('try', 'أجب عن الأسئلة الثلاثة أولًا.'); return; }
            const result = buildCheckResult(checks, worldId, form, answers);
            emit(result);
            const recs = records;
            const pp = prePost(checks, summarize(catalog, recs), recs)[worldId];
            const text = form === 'pre'
              ? `سجّلنا إجاباتك (${result.outcome.score}/3). بعد أن تتعلّم في هذا العالم، جرّب «فحص بعد التعلّم».`
              : pp.pre ? `قبل: ${pp.pre.score}/3 ← بعد: ${result.outcome.score}/3` : `نتيجتك: ${result.outcome.score}/3`;
            setView(
              el('nav', { class: 'crumbs' }, [el('button', { type: 'button', class: 'link', text: '→ تقدّمي', onclick: renderProgress })]),
              el('h1', { tabindex: '-1', text: world.title }),
              el('p', { class: 'done', text }),
              el('button', { type: 'button', class: 'primary', text: 'تقدّمي', onclick: renderProgress }),
            );
            root.querySelector('h1').focus();
          },
        }),
        fb,
      ]),
    );
    root.querySelector('h1').focus();
  }

  // ---------- Final mission ----------

  function stepFrame(k, body) {
    const step = mission.steps[k];
    const world = catalog.worlds.find((w) => w.id === step.world);
    setView(
      el('nav', { class: 'crumbs' }, [el('button', { type: 'button', class: 'link', text: '→ تقدّمي', onclick: renderProgress })]),
      el('h1', { text: mission.title }),
      Object.keys(mp.items).length ? el('p', { class: 'restart' }, [confirmButton('ابدأ المهمة من جديد', 'متأكد؟ اضغط مرة ثانية', restartMission)]) : null,
      el('ol', { class: 'steps', 'aria-label': 'خطوات المهمة' }, mission.steps.map((st, i) => el('li', {
        class: `${i === k ? 'current' : ''}${stepSolved(st, mp) ? ' done' : ''}`, 'aria-current': i === k ? 'step' : null,
      }, [`${stepSolved(st, mp) ? '✓ ' : ''}${st.title}`]))),
      el('section', { class: 'panel' }, [
        el('p', { class: 'step-world', text: `الخطوة ${k + 1} من ${mission.steps.length} · ${world.title}` }),
        el('h2', { tabindex: '-1', id: 'step-h', text: step.title }),
        el('p', { class: 'lead', text: step.lead }),
        ...body,
        stepSolved(step, mp) ? el('button', {
          type: 'button', class: 'primary next', text: k + 1 < mission.steps.length ? 'الخطوة التالية' : 'شاهد ملصقك',
          onclick: () => renderMission(k + 1 < mission.steps.length ? k + 1 : undefined),
        }) : null,
      ]),
    );
  }

  function record(itemId, answer) {
    const res = gradeMissionItem(mission, itemId, answer);
    mp.items[itemId] = recordMissionAttempt(mp.items[itemId], res);
    saveMission();
    return res;
  }

  function choiceRow(item, options, label) {
    const s = mp.items[item.id];
    const ok = s?.lastAnswer != null && gradeMissionItem(mission, item.id, s.lastAnswer).correct;
    return el('div', { class: 'choices', role: 'group', 'aria-label': label }, options.map((o) => {
      const chosen = s?.lastAnswer === o.id;
      return el('button', {
        type: 'button', class: `choice${chosen ? (ok ? ' ok' : ' try') : ''}`, 'aria-pressed': String(chosen), 'data-id': o.id, 'data-item': item.id,
        onclick: () => item.onPick(o.id),
      }, [
        o.rgb ? el('span', { class: 'swatch', style: `background:rgb(${o.rgb.join(',')})`, 'aria-hidden': 'true' }) : null,
        o.symbol ? el('span', { class: 'sym', 'aria-hidden': 'true', text: o.symbol }) : null,
        o.text,
      ]);
    }));
  }

  function replyBubble(reply) {
    if (!reply) return null;
    const notes = [];
    if (reply.kind === 'answer' && !reply.onTopic) notes.push('الموضوع غير الذي أردته!');
    if (reply.kind === 'answer' && !reply.simple) notes.push('الكلمات صعبة.');
    if (reply.overflow) notes.push('الرد طويل جدًا.');
    return el('div', { class: `reply${reply.overflow ? ' long' : ''}` }, [
      el('p', { class: 'reply-who', text: 'المساعد الذكي:' }),
      el('div', { class: 'reply-body' }, reply.lines.map((l) => el('p', { text: l }))),
      notes.length ? el('p', { class: 'reply-notes', text: `لاحظ: ${notes.join(' ')}` }) : null,
      el('p', { class: 'example-label', text: mission.exampleLabel }),
    ]);
  }

  function renderMission(stepIndex, after = null) {
    const k = stepIndex ?? resumeStep(mission, mp);
    if (k === null) { renderPoster(); return; }
    const step = mission.steps[k];
    const fb = feedback();
    let body;

    if (step.id === 'ask') {
      const item = step.items[0];
      const draft = mp.drafts[item.id];
      const area = el('textarea', { id: 'mission-input', rows: '3', maxlength: String(MAX_LENGTH), class: 'prompt-input', dir: 'rtl', lang: 'ar' });
      area.value = draft ?? '';
      const reply = draft ? missionReply(mission, draft) : null;
      const s = mp.items[item.id];
      body = [
        el('p', { class: 'goal', text: step.task.goal }),
        el('label', { for: 'mission-input', class: 'ask', text: 'أمرك:' }),
        area,
        el('button', {
          type: 'button', class: 'primary', text: 'أرسل للمساعد',
          onclick: () => {
            const res = record(item.id, area.value);
            if (res.reason === 'blocked') { fb.show('try', mission.safetyMessages[res.blocked]); return; }
            mp.drafts[item.id] = area.value.trim();
            saveMission();
            renderMission(k, { kind: res.correct ? 'ok' : 'try', text: res.correct ? step.feedbackOk : `المدرب: ${res.evaluation.tip}`, focus: res.correct ? '.next' : '#mission-input' });
          },
        }),
        fb,
        replyBubble(reply),
        s?.history?.length > 1 ? el('p', { class: 'history', text: `محاولاتك: ${s.history.map((n) => `${n}/4`).join(' ← ')}` }) : null,
      ];
    } else if (step.id === 'check') {
      // One sentence at a time: verdict first, then the deciding card.
      const claims = step.claims;
      const solvedClaim = (c) => step.items.filter((i) => i.claim === c.id).every((i) => mp.items[i.id]?.correct);
      const ci = after?.claim ?? Math.max(0, claims.findIndex((c) => !solvedClaim(c)));
      const claim = claims[ci];
      const vItem = step.items.find((i) => i.claim === claim.id && i.type === 'verdict');
      const eItem = step.items.find((i) => i.claim === claim.id && i.type === 'evidence');
      const pick = (it, kind) => (v) => {
        const res = record(it.id, v);
        const f = step.feedback;
        renderMission(k, {
          claim: ci,
          kind: res.correct ? 'ok' : 'try',
          text: kind === 'verdict' ? (res.correct ? f.verdictOk : f.verdictTry) : (res.correct ? f.evidenceOk : f.evidenceTry),
          focus: solvedClaim(claim) ? '.claim-next, .next'
            : res.correct && kind === 'verdict' ? `[data-item="${eItem.id}"]` : `[data-item="${it.id}"][data-id="${v}"]`,
        });
      };
      const nextClaim = claims.findIndex((c, i) => i !== ci && !solvedClaim(c));
      body = [
        el('div', { class: 'reply' }, [
          el('p', { class: 'reply-who', text: 'المساعد الذكي:' }),
          el('p', {}, claims.flatMap((c, i) => [i ? ' ' : null, el('span', { class: `sentence${i === ci ? ' current' : ''}${solvedClaim(c) ? ' solved' : ''}`, text: c.text + (solvedClaim(c) ? ' ✓' : '') })])),
          el('p', { class: 'example-label', text: mission.exampleLabel }),
        ]),
        el('div', { class: 'cards' }, step.cards.map((c) => el('article', { class: 'ev' }, [
          el('h3', { text: `بطاقة «${c.title}»` }),
          el('p', { text: c.text }),
          el('a', { class: 'ref', href: c.source.url, target: '_blank', rel: 'noopener noreferrer', text: 'المرجع (للمعلّم، بالإنجليزية)' }),
        ]))),
        el('p', { class: 'ask' }, ['الجملة: ', el('q', { text: claim.text })]),
        el('p', { class: 'ask small', text: '1. ما حكمك؟' }),
        choiceRow({ ...vItem, onPick: pick(vItem, 'verdict') }, step.verdicts, 'الحكم'),
        mp.items[vItem.id] ? el('p', { class: 'ask small', text: '2. أي بطاقة تحسمها؟' }) : null,
        mp.items[vItem.id] ? choiceRow({ ...eItem, onPick: pick(eItem, 'evidence') }, [...step.cards.map((c) => ({ id: c.id, text: c.title })), step.noCard], 'البطاقة') : null,
        fb,
        solvedClaim(claim) && nextClaim !== -1 ? el('button', { type: 'button', class: 'secondary claim-next', text: 'الجملة التالية', onclick: () => renderMission(k, { claim: nextClaim }) }) : null,
      ];
    } else {
      body = [
        ...step.items.flatMap((it) => [
          el('p', { class: 'ask', text: it.prompt }),
          choiceRow({
            ...it,
            onPick: (v) => {
              const res = record(it.id, v);
              renderMission(k, { kind: res.correct ? 'ok' : 'try', text: res.correct ? it.feedback.ok : it.feedback.try, focus: `[data-item="${it.id}"][data-id="${v}"]` });
            },
          }, it.options, it.prompt),
        ]),
        fb,
      ];
    }

    stepFrame(k, body);
    if (after?.text) {
      const node = root.querySelector('.feedback');
      requestAnimationFrame(() => { node.className = `feedback ${after.kind}`; node.textContent = (after.kind === 'ok' ? '✓ ' : '↻ ') + after.text; });
    }
    const solved = stepSolved(step, mp);
    (after && root.querySelector(solved ? '.next' : after.focus ?? '#step-h') || root.querySelector('#step-h'))?.focus();
  }

  function renderPoster() {
    const poster = buildPoster(mission, mp);
    const st = missionStatus(mission, mp);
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
        el('ul', {}, poster.removed.map((r) => el('li', {}, [el('s', { text: r.text }), ` ${r.verdict === 'incorrect' ? '(خاطئة)' : '(غير مدعومة)'}`]))),
      ]),
      el('p', { class: 'done', text: mission.poster.done }),
      el('p', { class: 'overall', text: `نتيجتك في المهمة: ${st.correct} من ${st.total}` }),
      el('div', { class: 'finish' }, [
        el('button', {
          type: 'button', class: 'primary', text: 'أنهيت المهمة',
          onclick: () => { emit(buildMissionResult(mission, mp)); msg.textContent = 'سُجّلت المهمة. شاهد إنجازاتك في صفحة «تقدّمي».'; },
        }),
        el('button', { type: 'button', class: 'secondary', text: 'تقدّمي', onclick: () => { showingDemo = false; renderProgress(); } }),
        confirmButton('ابدأ المهمة من جديد', 'متأكد؟ اضغط مرة ثانية', restartMission),
        msg,
      ]),
    );
    root.querySelector('h1').focus();
  }

  renderProgress();
  return { getRecords: () => structuredClone(records), resetMission: () => { mp = emptyMissionProgress(mission); saveMission(); } };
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
