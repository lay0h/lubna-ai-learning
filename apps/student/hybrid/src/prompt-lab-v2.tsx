import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { CompanionMessage } from './companion-message';
import { LessonProgress } from './lesson-progress';
import { LessonChoices, LessonContinue, LessonIntro } from './lesson-flow';
import type { PromptLabCommand, PromptLabData, PromptLabOption, PromptLabState } from './activity-adapter';
import { checkSafety } from './upstream/t12/prompt-rubric-v1.js';
import './prompt-lab-v2.css';

type Cue = 'challenge' | 'encourage' | 'celebrate';
type Send = (stage: string, command: PromptLabCommand, data?: PromptLabData) => Promise<PromptLabState>;

function safetyMessage(text: string) {
  const result = checkSafety(text);
  if (result.ok) return '';
  if (result.reason === 'empty') return 'اكتب طلبك أول، وبعدها نكمل.';
  if (result.reason === 'too-long') return 'خل طلبك أقصر من ٣٠٠ حرف.';
  if (result.reason === 'personal-info') return 'لا تكتب معلوماتك الخاصة هنا. امسحها وجرب طلبًا ثانيًا.';
  return 'خل كلامنا لطيفًا، وجرب صياغة ثانية.';
}

function Reply({ label, text }: { label: string; text: string }) {
  return <article className="plv2-reply" aria-label="رد تعليمي معد مسبقًا">
    <small>{label}</small><p>{text}</p>
  </article>;
}

function Choice({ option, selected, onClick, disabled = false }: {
  option: PromptLabOption; selected: boolean; onClick: () => void; disabled?: boolean;
}) {
  return <button type="button" className={`plv2-choice${selected ? ' selected' : ''}`} aria-pressed={selected} disabled={disabled} onClick={onClick}>
    {option.label ?? option.prompt ?? option.id}
  </button>;
}

export function PromptLabV2({ initial, avatar, send, cue }: {
  initial: PromptLabState; avatar: ReactNode; send: Send; cue: (value: Cue) => void;
}) {
  const [state, setState] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [entryDone, setEntryDone] = useState(initial.complete || initial.revision > 1 || initial.index > 0);
  const [reflection, setReflection] = useState('');
  const [selections, setSelections] = useState<Record<string, string>>(() => initial.current?.selection ?? {});
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [localFeedback, setLocalFeedback] = useState(initial.stage === 'prompt-coach' && (initial.current?.practiceSubmissions ?? 0) > 0 ? 'بداية حلوة! قارن طلبك بالمهمة وعدّله إذا احتجت. نصك ما ينحفظ.' : '');
  const [localHint, setLocalHint] = useState(initial.hint ?? '');
  const [criteria, setCriteria] = useState<string[]>([]);
  const titleRef = useRef<HTMLHeadingElement>(null);
  const current = state.current;
  const itemKey = current?.id ?? '';
  const selectedParts = current?.parts ?? [];
  const reply = useMemo(() => {
    if (!current || !selectedParts.length) return '';
    const value = (partId: string) => selectedParts.find(part => part.id === partId)?.options.find(option => option.id === selections[partId])?.label ?? '';
    if (itemKey === 'PL03-party') {
      const action = selections.action === 'action0' ? 'اقترح' : 'اكتب قصة عن حفل فيه';
      const audience = value('audience');
      return `${action} ${value('count')} ${audience} ${value('format')}.`.replace(/\s+/g, ' ').trim();
    }
    return `${selectedParts.map(part => value(part.id)).filter(Boolean).join(' ')}.`;
  }, [current, itemKey, selectedParts, selections]);
  const localDraft = drafts[itemKey] ?? '';
  const canSendLocal = !!localDraft.trim() && !busy;

  useEffect(() => {
    titleRef.current?.focus({ preventScroll: true });
  }, []);

  useEffect(() => {
    setSelections(state.current?.selection ?? {});
    setLocalFeedback(state.stage === 'prompt-coach' && (state.current?.practiceSubmissions ?? 0) > 0 ? 'بداية حلوة! قارن طلبك بالمهمة وعدّله إذا احتجت. نصك ما ينحفظ.' : '');
    setLocalHint(state.hint ?? '');
    setCriteria([]);
  }, [state.stage, state.index, state.current?.id]);

  async function act(command: PromptLabCommand, data: PromptLabData = {}) {
    if (busy) return;
    setBusy(true); setError('');
    try {
      const next = await send(state.stage, command, { item: current?.id, ...data });
      setState(next);
      if (command === 'hint' && next.hint) setLocalHint(next.hint);
      if (command === 'answer' && state.stage === 'different-prompts') {
        setReflection(next.feedback?.message ?? '');
        setState(await send(state.stage, 'next', { item: current?.id }));
      }
      if (command === 'answer' || command === 'send' || command === 'lock-independent') cue('encourage');
      else if (command === 'next' || command === 'resend') cue('challenge');
      else if (command === 'complete') cue('celebrate');
    } catch (issue) {
      setError((issue as Error).message || 'تعذّر حفظ التقدم. حاول مرة ثانية.');
    } finally { setBusy(false); }
  }

  async function reveal(optionId: string) {
    await act('reveal', { value: optionId });
  }

  async function localPracticeStep() {
    const problem = safetyMessage(localDraft);
    if (problem) { setError(problem); return; }
    await act('practice-step');
    setLocalFeedback('بداية حلوة! قارن طلبك بالمهمة وعدّله إذا احتجت. نصك ما ينحفظ.');
  }

  if (!current && !state.complete) return <section className="plv2-shell" dir="rtl" lang="ar"><p role="status">ما قدرنا نفتح المحطة. ارجع للخريطة وحاول مرة ثانية.</p></section>;

  const entering = !entryDone && !state.complete;
  const opening = state.stage === 'different-prompts'
    ? 'جرّب طلبين لنفس المهمة وشوف وش يختلف في الردّين. التفاصيل في كلامنا تساعدني أفهم وش تبي.' : state.intro;
  const conclusion = 'كل ما كان طلبنا أوضح وفيه تفاصيل أكثر، ساعدنا الذكاء الاصطناعي يفهم وش نبي!';
  const dialogue = entering
    ? { scene: 'prompt-entry', message: opening }
    : state.complete
      ? state.stage === 'refine-compare'
        ? { scene: 'prompt-finish', message: state.closingBubbles.join(' ') }
        : { scene: `prompt-${state.stage}-closing`, message: state.stage === 'different-prompts' ? conclusion : state.closing }
      : { scene: `prompt-${current?.id}`, message: [localFeedback || state.feedback?.message || reflection || (current?.justificationSaved
        ? 'ثبّتت طلبك وتوضيحك. ما قيّمنا نصك حفاظًا على خصوصيتك، لكن تقدر تقارن بنفسك بين المهمة وطلبك.'
        : ''), current?.goal].filter(Boolean).join(' ') };

  return <section className="plv2-shell" dir="rtl" lang="ar" aria-label={state.title}>
    <LessonProgress current={state.index + 1} total={state.total} />
    <CompanionMessage {...dialogue} avatar={avatar}
      state={entering ? 'explain' : state.complete ? 'completion' : localFeedback || state.feedback ? 'practice-feedback' : 'prompt'} />
    <h2 ref={titleRef} className="lesson-title" tabIndex={-1}>{state.title}</h2>

    <LessonIntro started={!entering} start={() => { setEntryDone(true); cue('challenge'); }}>{state.entryCta || 'خلّنا نجرب!'}</LessonIntro>

    {!entering && <>
      {state.complete ? state.stage === 'refine-compare' && <div className="plv2-finish">
        <p>{state.celebration}</p>
      </div> : current && <>
        {state.stage === 'different-prompts' && <>
          <div className="plv2-grid">
          {current.options?.map(option => <article className="plv2-prompt-card" key={option.id}>
            <p>{option.prompt}</p>
            {current.revealed?.[option.id] ? <Reply label={state.replyLabel} text={current.revealed[option.id]} /> :
              <button type="button" className="plv2-secondary" disabled={busy} onClick={() => void reveal(option.id)}>{current.revealCta}</button>}
          </article>)}
          </div>
          {current.answered ? <LessonContinue disabled={busy} onClick={() => void act('next')} />
            : Object.keys(current.revealed ?? {}).length === 2 && <>
            <p className="plv2-question">{current.question}</p>
            <LessonChoices key={current.id} options={current.options?.map(option => ({ id: option.id, label: option.prompt ?? '' })) ?? []}
              busy={busy} onAnswer={value => void act('answer', { value })} />
          </>}
        </>}

        {state.stage === 'add-context' && <div className="plv2-stack">
          {!current.revealed ? <button className="plv2-primary" disabled={busy} onClick={() => void act('reveal')}>أرسل الطلب</button> : <>
            <article className="plv2-prompt-card"><strong>طلبك</strong><p>{current.prompt}</p><Reply label={state.replyLabel} text={current.beforeReply ?? ''} /></article>
            {!current.answered && <><p className="plv2-question">{current.question}</p><div className="plv2-choice-list">
              {current.options?.map(option => <Choice key={option.id} option={option} selected={current.selectedOption === option.id} onClick={() => void act('answer', { value: option.id })} />)}
            </div></>}
            {current.answered && !current.selectedCorrect && <LessonContinue disabled={busy} onClick={() => void act('next')} />}
            {current.selectedCorrect && !current.afterReply && <article className="plv2-prompt-card"><strong>الطلب بعد التعديل</strong><p>{current.improvedPrompt}</p><button className="plv2-primary" disabled={busy} onClick={() => void act('resend')}>{current.retryLabel}</button></article>}
            {current.afterReply && <><Reply label={state.replyLabel} text={current.afterReply} />
              {itemKey === 'PL02-study-format' && <div className="plv2-table-wrap"><table><caption>خطة المذاكرة</caption><thead><tr><th scope="col">اليوم</th><th scope="col">المادة</th><th scope="col">الوقت</th></tr></thead><tbody><tr><th scope="row">الأحد</th><td>رياضيات</td><td>٢٠ دقيقة</td></tr><tr><th scope="row">الاثنين</th><td>علوم</td><td>٢٠ دقيقة</td></tr><tr><th scope="row">الثلاثاء</th><td>قراءة</td><td>٢٠ دقيقة</td></tr></tbody></table></div>}
              <LessonContinue disabled={busy} onClick={() => void act('next')} />
            </>}
          </>}
        </div>}

        {state.stage === 'create-prompt' && <div className="plv2-stack">
          <div className="plv2-parts">{selectedParts.map(part => <fieldset key={part.id}>
            <legend>{part.label}</legend><div className="plv2-choice-list">{part.options.map(option => <Choice key={option.id} option={option} selected={selections[part.id] === option.id} onClick={() => setSelections(previous => ({ ...previous, [part.id]: option.id }))} />)}</div>
          </fieldset>)}</div>
          <article className="plv2-prompt-card"><strong>طلبك</strong><p aria-live="polite">{reply || 'اختر قطعة من كل مجموعة، وبيظهر طلبك هنا.'}</p></article>
          {current.reply && <Reply label={state.replyLabel} text={current.reply} />}
          {current.answered ? <LessonContinue disabled={busy} onClick={() => void act('next')} /> : <button className="plv2-primary" disabled={busy || selectedParts.some(part => !selections[part.id])} onClick={() => void act('send', { selections })}>{current.sendLabel}</button>}
          <p className="plv2-note">{state.replyLabel}</p>
        </div>}

        {state.stage === 'prompt-coach' && <div className="plv2-stack">
          <label className="plv2-field">اكتب طلبك هنا
            <textarea dir="rtl" maxLength={current.maxChars ?? 300} value={localDraft} onChange={event => setDrafts(previous => ({ ...previous, [itemKey]: event.target.value }))} aria-describedby="plv2-privacy plv2-length" />
          </label>
          <div className="plv2-meta"><small id="plv2-privacy">نصك يبقى على جهازك ولا ينحفظ.</small><small id="plv2-length">{new Intl.NumberFormat('ar').format(localDraft.length)} / ٣٠٠</small></div>
          <button className="plv2-primary" disabled={!canSendLocal} onClick={() => void localPracticeStep()}>{current.sendLabel}</button>
          {localFeedback && <div className="plv2-inline-actions">
            <button className="plv2-secondary" disabled={busy || (current.hintCount ?? 0) >= 4} onClick={() => void act('hint')}>أعطني تلميحًا</button>
            {current.hintCount! > 0 && <p aria-live="polite">{state.hint ?? localHint}</p>}
            <LessonContinue disabled={busy} onClick={() => void act('next')} />
          </div>}
        </div>}

        {state.stage === 'refine-compare' && <div className="plv2-stack">
          <article className="plv2-prompt-card"><strong>طلب صديقك</strong><p>{current.prompt}</p><Reply label={state.replyLabel} text={current.beforeReply ?? ''} /></article>
          <label className="plv2-field">اكتب طلبًا أوضح
            <textarea dir="rtl" maxLength={current.maxChars ?? 300} disabled={!!current.textSubmitted} value={localDraft} onChange={event => setDrafts(previous => ({ ...previous, [itemKey]: event.target.value }))} aria-describedby="plv2-final-privacy" />
          </label>
          {!current.textSubmitted ? <><small id="plv2-final-privacy">نصك يبقى على جهازك ولا ينحفظ. بعد تثبيته ما تقدر تعدّله.</small>
            <button className="plv2-primary" disabled={busy || !localDraft.trim() || !!safetyMessage(localDraft)} onClick={() => void act('lock-independent')}>{current.sendLabel}</button>
            {localDraft && safetyMessage(localDraft) && <p role="alert">{safetyMessage(localDraft)}</p>}
          </> : <>
            <article className="plv2-prompt-card"><strong>الطلب اللي كتبته</strong><p>{drafts[itemKey] || 'حافظنا على خصوصيتك؛ ما نحفظ نص طلبك بعد إغلاق المحطة.'}</p></article>
            {current.afterReply && <><p className="plv2-question">مثال للمقارنة، مو رد على نصك:</p><Reply label={state.replyLabel} text={current.afterReply} /></>}
            {!current.justificationSaved ? <>
              <p className="plv2-question">{current.comparisonQuestion}</p>
              <div className="plv2-choice-list">{current.justificationOptions?.map(option => <Choice key={option.id} option={option} selected={criteria.includes(option.id)} onClick={() => setCriteria(previous => previous.includes(option.id) ? previous.filter(id => id !== option.id) : [...previous, option.id])} />)}</div>
              <button className="plv2-primary" disabled={busy || !criteria.length} onClick={() => void act('justification', { criteria })}>ثبّت توضيحي</button>
            </> : <>
              <button className="plv2-primary" disabled={busy} onClick={() => void act('complete')}>أنهي الرحلة</button>
            </>}
          </>}
        </div>}
      </>}
    </>}
    {error && <p className="plv2-error" role="alert">{error}</p>}
    {busy && <p className="plv2-status" role="status">جارٍ حفظ التقدم…</p>}
  </section>;
}
