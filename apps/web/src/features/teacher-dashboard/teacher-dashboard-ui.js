// T16 — Teacher dashboard: browser UI (prototype; T03 may re-skin it inside its shell).
// Usage: mountTeacherDashboard(root, { catalog, loadState, saveState, actors, demo })
// In the app, the actor comes from the T01 session and every action is a FastAPI call that runs the same
// rules on the server. Here the rules run in the browser on labelled sample data, to show the experience.

import {
  AccessError, ValidationError, assignLesson, assignmentsFor, auditHistory, boundsFor, classroomSummary, decide,
  pendingApprovals, setBounds, visibleClassrooms,
} from './teacher-controls.js';

const SKILL_TITLES = {
  'DA-01': 'التعرّف على الذكاء الاصطناعي حولنا',
  'VI-02': 'ألوان البكسل (RGB)',
  'VI-03': 'عدد البكسلات والتفاصيل',
  't13-claim-status': 'الحكم على الادعاءات بالأدلة',
  't13-relevant-evidence': 'اختيار الدليل المناسب',
  't13-prompt-context': 'إضافة السياق إلى الأمر',
  't13-prompt-improvement': 'تحسين الأوامر',
  't13-word-pattern': 'أنماط الكلمات',
  't13-word-context': 'المعنى من السياق',
  't13-human-responsibility': 'مسؤولية الإنسان',
  't13-responsible-use': 'الاستخدام المسؤول',
};
const REASONS = { high_mastery: 'إتقان مرتفع في أسئلة مستقلة' };
const ERRORS = {
  'bounds-out-of-range': 'المستويات من 1 إلى 3 فقط.',
  'bounds-not-ordered': 'الحد الأدنى يجب ألّا يكون أكبر من الحد الأعلى.',
  'beyond-bounds': 'هذا الانتقال أعلى من الحد الأعلى للفصل. تحتاج الموافقة إلى رفع الحد أولًا.',
  'already-decided': 'اتُّخذ قرار في هذا الطلب من قبل.',
  'already-assigned': 'هذا الدرس مُسند للفصل من قبل.',
  'unknown-activity': 'اختيار درس من القائمة مطلوب.',
  'invalid-date': 'التاريخ غير صحيح.',
  'not-your-classroom': 'ليس لديك صلاحية على هذا الفصل.',
  'not-a-teacher': 'هذه الصفحة للمعلّمين فقط.',
};
const AUDIT_TEXT = {
  'bounds-set': (d) => `تغيير حدود الصعوبة من ${d.before.minimum}–${d.before.maximum} إلى ${d.after.minimum}–${d.after.maximum}`,
  'approval-requested': (d, n) => `طلب المحرك التكيّفي نقل ${n(d.studentId)} إلى المستوى ${d.toLevel} في «${SKILL_TITLES[d.skillId] ?? d.skillId}»`,
  'approval-approved': (d, n) => `موافقة على نقل ${n(d.studentId)} إلى المستوى ${d.toLevel}${d.note ? ` (ملاحظة: ${d.note})` : ''}`,
  'approval-rejected': (d, n) => `رفض نقل ${n(d.studentId)} إلى المستوى ${d.toLevel}${d.note ? ` (ملاحظة: ${d.note})` : ''}`,
  'lesson-assigned': (d, _n, lesson) => `إسناد درس «${lesson(d.activityId)}»${d.dueDate ? ` حتى ${d.dueDate}` : ''}`,
};

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === 'class') node.className = v;
    else if (k === 'text') node.textContent = v;
    else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? '' : v);
  }
  for (const c of [].concat(children)) if (c != null && c !== false) node.append(c);
  return node;
}

const fmt = (iso) => new Date(iso).toLocaleString('ar-u-nu-latn', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit', timeZone: 'UTC' });
const newDecisionId = () => (globalThis.crypto?.randomUUID ? crypto.randomUUID() : `d-${Date.now()}-${Math.random().toString(36).slice(2)}`);

export function mountTeacherDashboard(root, { catalog, loadState, saveState, demo }) {
  root.classList.add('teacher-dashboard');
  root.setAttribute('dir', 'rtl');
  root.setAttribute('lang', 'ar');

  let state = loadState();
  let actor = demo.actors[0];
  let roomId = null;
  const commit = (next) => { state = next; saveState(state); };
  const setView = (...nodes) => root.replaceChildren(...nodes.filter((n) => n != null && n !== false));
  const lessonTitle = (id) => catalog.worlds.flatMap((w) => w.lessons).find((l) => l.activityId === id)?.title ?? (id === catalog.missionActivityId ? 'المهمة النهائية' : id);
  const studentName = (id) => state.students[id]?.name ?? id;
  const personName = (id) => (id === 'system:t13' ? 'المحرك التكيّفي' : demo.actors.find((a) => a.userId === id)?.name ?? id);

  function demoBar() {
    const select = el('select', {
      id: 'actor', onchange: (e) => { actor = demo.actors.find((a) => a.userId === e.target.value); roomId = null; render(); },
    }, demo.actors.map((a) => el('option', { value: a.userId, selected: a.userId === actor.userId, text: a.name })));
    return el('div', { class: 'demo-bar', role: 'note' }, [
      el('span', { class: 'demo-tag', text: 'بيانات تجريبية' }),
      el('label', { for: 'actor', text: 'جرّب بصفة: ' }), select,
      el('button', { type: 'button', class: 'link', text: 'أعد البيانات التجريبية', onclick: () => { commit(demo.reset()); render(); } }),
    ]);
  }

  function run(action, onError) {
    try { action(); return true; } catch (e) {
      if (e instanceof ValidationError || e instanceof AccessError) { onError(ERRORS[e.code] ?? e.code); return false; }
      throw e;
    }
  }

  function render(focusSel) {
    const rooms = visibleClassrooms(actor, state);
    if (actor.role !== 'teacher' || rooms.length === 0) {
      setView(demoBar(), el('h1', { tabindex: '-1', text: 'لوحة المعلّم' }), el('p', { class: 'denied', role: 'alert', text: ERRORS['not-a-teacher'] }));
      root.querySelector('h1').focus();
      return;
    }
    if (!rooms.some((r) => r.id === roomId)) roomId = rooms[0].id;
    const summary = classroomSummary(actor, state, roomId, catalog);
    const pending = pendingApprovals(actor, state, roomId);
    const bounds = boundsFor(state, roomId);

    // Pending approvals
    const approvalCard = (a) => {
      const msg = el('p', { class: 'feedback', role: 'status', 'aria-live': 'polite' });
      const note = el('input', { type: 'text', class: 'note', maxlength: '200', placeholder: 'ملاحظة (اختياري)', 'aria-label': `ملاحظة على طلب ${studentName(a.studentId)}` });
      const act = (decision) => (e) => {
        e.currentTarget.disabled = true;
        const ok = run(() => commit(decide(actor, state, a.id, { decision, note: note.value, decisionId: newDecisionId() })), (t) => { msg.textContent = `↻ ${t}`; e.currentTarget.disabled = false; });
        if (ok) render('#pending-h');
      };
      const why = a.reason && typeof a.reason === 'object'
        ? `${REASONS[a.reason.code] ?? a.reason.code}: تقدير الإتقان ${Math.round(a.reason.probability * 100)}٪ بعد ${a.reason.observations} أسئلة مستقلة.`
        : null;
      return el('li', { class: `approval${a.beyondBounds ? ' beyond' : ''}` }, [
        el('p', { class: 'who' }, [el('b', { text: studentName(a.studentId) }), ` · ${SKILL_TITLES[a.skillId] ?? a.skillId}`]),
        el('p', { class: 'move', text: `من المستوى ${a.fromLevel} إلى المستوى ${a.toLevel}` }),
        why ? el('p', { class: 'why', text: `لماذا؟ ${why}` }) : null,
        a.beyondBounds ? el('p', { class: 'warn', text: `أعلى من الحد الأعلى للفصل (${bounds.maximum}). تحتاج الموافقة إلى رفع الحد في «حدود الصعوبة» أولًا.` }) : null,
        note,
        el('div', { class: 'actions' }, [
          el('button', { type: 'button', class: 'primary', text: 'موافقة', disabled: a.beyondBounds, onclick: act('approved') }),
          el('button', { type: 'button', class: 'secondary', text: 'رفض', onclick: act('rejected') }),
        ]),
        msg,
      ]);
    };

    // Bounds form
    const levelSelect = (id, value) => el('select', { id }, [1, 2, 3].map((n) => el('option', { value: String(n), selected: n === value, text: String(n) })));
    const minSel = levelSelect('b-min', bounds.minimum);
    const maxSel = levelSelect('b-max', bounds.maximum);
    const boundsMsg = el('p', { class: 'feedback', role: 'status', 'aria-live': 'polite' });
    const saveBounds = () => {
      const ok = run(() => commit(setBounds(actor, state, roomId, { minimum: Number(minSel.value), maximum: Number(maxSel.value) })), (t) => { boundsMsg.className = 'feedback try'; boundsMsg.textContent = `↻ ${t}`; });
      if (ok) { render('#bounds-h'); requestAnimationFrame(() => { const m = root.querySelector('#bounds-msg'); m.className = 'feedback ok'; m.textContent = '✓ حُفظت الحدود.'; }); }
    };
    boundsMsg.id = 'bounds-msg';

    // Assignments form
    const lessonSel = el('select', { id: 'a-lesson' }, [
      el('option', { value: '', text: '— الدرس —' }),
      ...catalog.worlds.map((w) => el('optgroup', { label: w.title }, w.lessons.map((l) => el('option', { value: l.activityId, text: l.title })))),
      el('option', { value: catalog.missionActivityId, text: 'المهمة النهائية' }),
    ]);
    const dateInput = el('input', { type: 'date', id: 'a-date' });
    const assignMsg = el('p', { class: 'feedback', role: 'status', 'aria-live': 'polite' });
    const doAssign = () => {
      const ok = run(() => commit(assignLesson(actor, state, roomId, { activityId: lessonSel.value, dueDate: dateInput.value || null }, catalog)), (t) => { assignMsg.className = 'feedback try'; assignMsg.textContent = `↻ ${t}`; });
      if (ok) render('#assign-h');
    };

    const history = auditHistory(actor, state, roomId);

    setView(
      demoBar(),
      el('h1', { tabindex: '-1', text: 'لوحة المعلّم' }),
      el('p', { class: 'hello', text: `أهلًا ${actor.name}. تظهر هنا فصولك فقط.` }),
      el('div', { class: 'tabs', role: 'tablist', 'aria-label': 'فصولي' }, rooms.map((r) => el('button', {
        type: 'button', role: 'tab', class: 'tab', 'aria-selected': String(r.id === roomId), text: r.name,
        onclick: () => { roomId = r.id; render('.tab[aria-selected="true"]'); },
      }))),

      el('section', { class: 'card', 'aria-labelledby': 'pending-h' }, [
        el('h2', { id: 'pending-h', tabindex: '-1', text: `طلبات تنتظر قرارك (${pending.length})` }),
        pending.length
          ? el('ul', { class: 'approvals' }, pending.map(approvalCard))
          : el('p', { class: 'muted', text: 'لا توجد طلبات معلّقة.' }),
      ]),

      el('section', { class: 'card', 'aria-labelledby': 'sum-h' }, [
        el('h2', { id: 'sum-h', text: `ملخص الفصل (${summary.studentCount} طلاب)` }),
        el('p', { class: 'muted small', text: 'من النتائج المسجّلة فقط. «أكمل» و«أتقن» محسوبان بشكل منفصل.' }),
        el('table', { class: 'students stack' }, [
          el('thead', {}, [el('tr', {}, ['الطالب', 'أكمل', 'أتقن', 'قد يحتاج مساعدة في', 'طلبات'].map((h) => el('th', { scope: 'col', text: h })))]),
          el('tbody', {}, summary.students.map((s) => el('tr', {}, [
            el('td', { 'data-l': 'الطالب' }, [el('b', { text: s.name })]),
            el('td', { 'data-l': 'أكمل', class: 'num', text: s.started ? `${s.completed} من ${s.total}` : 'لم يبدأ' }),
            el('td', { 'data-l': 'أتقن', class: 'num', text: String(s.mastered) }),
            el('td', { 'data-l': 'قد يحتاج مساعدة في', text: s.needsHelp.length ? s.needsHelp.join('، ') : '—' }),
            el('td', { 'data-l': 'طلبات', class: 'num', text: s.pending ? `${s.pending} معلّق` : '—' }),
          ]))),
        ]),
        el('details', { class: 'by-lesson' }, [
          el('summary', { text: 'حسب الدرس' }),
          el('ul', {}, summary.byLesson.map((l) => el('li', {}, [
            el('span', { class: 'l-title', text: `${l.world} · ${l.title}` }),
            el('span', { class: 'bar', role: 'img', 'aria-label': `أكمله ${l.completed} من ${l.of}` }, [el('span', { class: 'bar-fill', style: `width:${l.of ? Math.round((l.completed / l.of) * 100) : 0}%` })]),
            el('span', { class: 'l-nums', text: `أكمله ${l.completed} · أتقنه ${l.mastered} من ${l.of}` }),
          ]))),
        ]),
      ]),

      el('section', { class: 'card', 'aria-labelledby': 'bounds-h' }, [
        el('h2', { id: 'bounds-h', tabindex: '-1', text: 'حدود الصعوبة' }),
        el('p', { class: 'muted small', text: 'المحرك التكيّفي لا يقترح لطلاب هذا الفصل مستوى خارج هذه الحدود. المستويات من 1 إلى 3.' }),
        el('div', { class: 'row' }, [
          el('label', { for: 'b-min', text: 'الحد الأدنى' }), minSel,
          el('label', { for: 'b-max', text: 'الحد الأعلى' }), maxSel,
          el('button', { type: 'button', class: 'primary', text: 'حفظ الحدود', onclick: saveBounds }),
        ]),
        boundsMsg,
      ]),

      el('section', { class: 'card', 'aria-labelledby': 'assign-h' }, [
        el('h2', { id: 'assign-h', tabindex: '-1', text: 'الواجبات' }),
        el('div', { class: 'row' }, [
          el('label', { for: 'a-lesson', text: 'الدرس' }), lessonSel,
          el('label', { for: 'a-date', text: 'حتى تاريخ (اختياري)' }), dateInput,
          el('button', { type: 'button', class: 'primary', text: 'إسناد الدرس', onclick: doAssign }),
        ]),
        assignMsg,
        el('ul', { class: 'assignments' }, assignmentsFor(actor, state, roomId).map((a) => el('li', { text: `${lessonTitle(a.activityId)}${a.dueDate ? ` · حتى ${a.dueDate}` : ''}` }))),
      ]),

      el('section', { class: 'card', 'aria-labelledby': 'audit-h' }, [
        el('h2', { id: 'audit-h', text: 'سجل القرارات' }),
        history.length ? el('ol', { class: 'audit' }, history.map((e) => el('li', {}, [
          el('time', { datetime: e.at, text: fmt(e.at) }),
          el('span', { class: 'by', text: personName(e.by) }),
          el('span', { text: (AUDIT_TEXT[e.type] ?? (() => e.type))(e.details, studentName, lessonTitle) }),
        ]))) : el('p', { class: 'muted', text: 'لا يوجد شيء بعد.' }),
      ]),
    );
    (focusSel && root.querySelector(focusSel) || root.querySelector('h1'))?.focus();
  }

  render();
  return { getState: () => structuredClone(state) };
}
