import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { CompanionMessage } from './companion-message';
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

export function PromptLabV2({ initial, avatar, send, close, cue }: {
  initial: PromptLabState; avatar: ReactNode; send: Send; close: () => void; cue: (value: Cue) => void;
}) {
  const [state, setState] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [entryDone, setEntryDone] = useState(initial.stage !== 'different-prompts' || initial.index > 0);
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

  if (!current && !state.complete) return <section className="plv2-shell" dir="rtl" lang="ar"><p role="status">ما قدرنا نفتح المحطة. ارجع للخريطة وحاول مرة ثانية.</p><button className="plv2-secondary" onClick={close}>رجوع للخريطة</button></section>;

  return <section className="plv2-shell" dir="rtl" lang="ar" aria-label={state.title}>
    <header className="plv2-header">
      <button type="button" className="plv2-secondary" onClick={close}>رجوع للمحطات</button>
      <div><p className="plv2-kicker">عالم الأوامر</p><h2 ref={titleRef} tabIndex={-1}>{state.title}</h2></div>
      <span className="plv2-progress" aria-label={`التحدي ${Math.min(state.index + 1, state.total)} من ${state.total}`}>{new Intl.NumberFormat('ar').format(Math.min(state.index + 1, state.total))} / {new Intl.NumberFormat('ar').format(state.total)}</span>
    </header>

    {state.stage === 'different-prompts' && !entryDone && <div className="plv2-welcome">
      {state.entryBubbles.map((message, index) => <CompanionMessage key={index} scene={`prompt-entry-${index}`} message={message} avatar={avatar} state="explain" />)}
      <button type="button" className="plv2-primary" onClick={() => { setEntryDone(true); cue('challenge'); }}>{state.entryCta}</button>
    </div>}

    {(entryDone || state.stage !== 'different-prompts') && <>
      {!state.complete && <CompanionMessage scene={`prompt-${state.stage}-intro`} message={state.intro} avatar={avatar} state="prompt" />}
      {state.complete ? <div className="plv2-finish">
        {state.stage === 'refine-compare' ? <>
          {state.closingBubbles.map((message, index) => <CompanionMessage key={index} scene={`prompt-finish-${index}`} message={message} avatar={avatar} state="completion" />)}
          <p>{state.celebration}</p><small>هذا إكمال للمحطة، مو نتيجة إتقان.</small>
        </> : <CompanionMessage scene={`prompt-${state.stage}-closing`} message={state.closing} avatar={avatar} state="completion" />}
        <button type="button" className="plv2-primary" onClick={close}>{state.stage === 'refine-compare' ? 'العودة لعالم الأوامر' : 'العودة للمحطات'}</button>
      </div> : current && <>
        <div className="plv2-task">
          <p className="plv2-task-label">مهمتك</p><p>{current.goal}</p>
        </div>

        {state.stage === 'different-prompts' && <div className="plv2-grid">
          <p className="plv2-question">{current.question}</p>
          {current.options?.map(option => <article className="plv2-prompt-card" key={option.id}>
            <p>{option.prompt}</p>
            {current.revealed?.[option.id] ? <Reply label={state.replyLabel} text={current.revealed[option.id]} /> :
              <button type="button" className="plv2-secondary" disabled={busy} onClick={() => void reveal(option.id)}>{current.revealCta}</button>}
          </article>)}
          {Object.keys(current.revealed ?? {}).length === 2 && <>
            <p className="plv2-question">{current.question}</p>
            {current.options?.map(option => <Choice key={option.id} option={{ id: option.id, label: option.prompt }} selected={current.selectedOption === option.id} disabled={!!current.solved} onClick={() => void act('answer', { value: option.id })} />)}
          </>}
          {state.feedback && <CompanionMessage scene="compare-feedback" message={state.feedback.message} avatar={avatar} state={state.feedback.kind === 'correct' ? 'practice-feedback' : 'explain'} />}
          {current.solved && <button className="plv2-primary" disabled={busy} onClick={() => void act('next')}>{state.index + 1 === state.total ? 'أنهي المحطة' : 'التحدي التالي'}</button>}
        </div>}

        {state.stage === 'add-context' && <div className="plv2-stack">
          {!current.revealed ? <button className="plv2-primary" disabled={busy} onClick={() => void act('reveal')}>أرسل الطلب</button> : <>
            <article className="plv2-prompt-card"><strong>طلبك</strong><p>{current.prompt}</p><Reply label={state.replyLabel} text={current.beforeReply ?? ''} /></article>
            {!current.selectedCorrect && <><p className="plv2-question">{current.question}</p><div className="plv2-choice-list">
              {current.options?.map(option => <Choice key={option.id} option={option} selected={current.selectedOption === option.id} onClick={() => void act('answer', { value: option.id })} />)}
            </div></>}
            {state.feedback && <CompanionMessage scene="context-feedback" message={state.feedback.message} avatar={avatar} state="practice-feedback" />}
            {current.selectedCorrect && !current.afterReply && <article className="plv2-prompt-card"><strong>الطلب بعد التعديل</strong><p>{current.improvedPrompt}</p><button className="plv2-primary" disabled={busy} onClick={() => void act('resend')}>{current.retryLabel}</button></article>}
            {current.afterReply && <><Reply label={state.replyLabel} text={current.afterReply} />
              {itemKey === 'PL02-study-format' && <div className="plv2-table-wrap"><table><caption>خطة المذاكرة</caption><thead><tr><th scope="col">اليوم</th><th scope="col">المادة</th><th scope="col">الوقت</th></tr></thead><tbody><tr><th scope="row">الأحد</th><td>رياضيات</td><td>٢٠ دقيقة</td></tr><tr><th scope="row">الاثنين</th><td>علوم</td><td>٢٠ دقيقة</td></tr><tr><th scope="row">الثلاثاء</th><td>قراءة</td><td>٢٠ دقيقة</td></tr></tbody></table></div>}
              <button className="plv2-primary" disabled={busy} onClick={() => void act('next')}>{state.index + 1 === state.total ? 'أنهي المحطة' : 'التحدي التالي'}</button>
            </>}
          </>}
        </div>}

        {state.stage === 'create-prompt' && <div className="plv2-stack">
          <div className="plv2-parts">{selectedParts.map(part => <fieldset key={part.id}>
            <legend>{part.label}</legend><div className="plv2-choice-list">{part.options.map(option => <Choice key={option.id} option={option} selected={selections[part.id] === option.id} onClick={() => setSelections(previous => ({ ...previous, [part.id]: option.id }))} />)}</div>
          </fieldset>)}</div>
          <article className="plv2-prompt-card"><strong>طلبك</strong><p aria-live="polite">{reply || 'اختر قطعة من كل مجموعة، وبيظهر طلبك هنا.'}</p></article>
          {current.reply && <Reply label={state.replyLabel} text={current.reply} />}
          {state.feedback && <CompanionMessage scene="build-feedback" message={state.feedback.message} avatar={avatar} state={current.lastCorrect ? 'practice-feedback' : 'explain'} />}
          {current.solved ? <button className="plv2-primary" disabled={busy} onClick={() => void act('next')}>{state.index + 1 === state.total ? 'أنهي المحطة' : 'التحدي التالي'}</button> : <button className="plv2-primary" disabled={busy || selectedParts.some(part => !selections[part.id])} onClick={() => void act('send', { selections })}>{current.sendLabel}</button>}
          <p className="plv2-note">{state.replyLabel}</p>
        </div>}

        {state.stage === 'prompt-coach' && <div className="plv2-stack">
          <label className="plv2-field">اكتب طلبك هنا
            <textarea dir="rtl" maxLength={current.maxChars ?? 300} value={localDraft} onChange={event => setDrafts(previous => ({ ...previous, [itemKey]: event.target.value }))} aria-describedby="plv2-privacy plv2-length" />
          </label>
          <div className="plv2-meta"><small id="plv2-privacy">نصك يبقى على جهازك ولا ينحفظ.</small><small id="plv2-length">{new Intl.NumberFormat('ar').format(localDraft.length)} / ٣٠٠</small></div>
          <button className="plv2-primary" disabled={!canSendLocal} onClick={() => void localPracticeStep()}>{current.sendLabel}</button>
          {localFeedback && <CompanionMessage scene="local-practice-feedback" message={localFeedback} avatar={avatar} state="practice-feedback" />}
          {localFeedback && <div className="plv2-inline-actions">
            <button className="plv2-secondary" disabled={busy || (current.hintCount ?? 0) >= 4} onClick={() => void act('hint')}>أعطني تلميحًا</button>
            {current.hintCount! > 0 && <p aria-live="polite">{state.hint ?? localHint}</p>}
            <button className="plv2-primary" disabled={busy} onClick={() => void act('next')}>{state.index + 1 === state.total ? 'أنهي المحطة' : 'التحدي التالي'}</button>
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
              <CompanionMessage scene="final-ungraded" message="ثبّتت طلبك وتوضيحك. ما قيّمنا نصك حفاظًا على خصوصيتك، لكن تقدر تقارن بنفسك بين المهمة وطلبك." avatar={avatar} state="practice-feedback" />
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
