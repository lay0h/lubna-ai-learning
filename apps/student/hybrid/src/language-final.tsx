import { useEffect, useRef, useState, type ReactNode } from 'react';
import { CompanionMessage } from './companion-message';
import { libraryCover } from './library-covers';
import './language-final.css';

type Starter = { id: string; question: string; answer?: string; answerLabel?: string };
type StarterChoice = { id: string; question: string };
export type JourneyState = {
  version: string;
  sourceVersion: string;
  revision: number;
  selected: StarterChoice | null;
  questions: StarterChoice[];
  showPicker: boolean;
  legacyPicker: boolean;
  locked: boolean;
  intro: string;
  afterQuestion: string;
};
type Question = {
  number: number;
  total: number;
  strand: string;
  strandTitle: string;
  prompt: string;
  assetIds: string[];
  options: { id: string; text: string; assetId?: string }[];
};
export type FinalState = {
  experience: 'll05-final';
  version: string;
  index: number;
  revision: number;
  complete: boolean;
  mastery: null;
  run: number;
  steps: { id: string; title: string; dialogue: string }[];
  starter: Starter | null;
  starterQuestions: StarterChoice[];
  closing: string;
  award: string;
  bridge: string;
  reviewNeeded: boolean;
  question?: Question;
};

type Cue = 'challenge' | 'encourage' | 'celebrate';

export function LanguageJourneyEntry({ state, avatar, busy, select }: {
  state: JourneyState;
  avatar: ReactNode;
  busy: boolean;
  select: (id: string) => Promise<JourneyState>;
}) {
  const [selected, setSelected] = useState(state.selected?.id ?? '');
  const [current, setCurrent] = useState(state);
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);
  useEffect(() => { setCurrent(state); setSelected(state.selected?.id ?? ''); }, [state]);
  if (!current.showPicker && !current.selected) return null;

  async function choose(id: string) {
    if (pending || current.locked) return;
    setPending(true); setError('');
    try {
      const next = await select(id);
      setCurrent(next); setSelected(next.selected?.id ?? id);
    } catch (issue) { setError((issue as Error).message || 'ما قدرنا نحفظ سؤالك. حاول مرة ثانية.'); }
    finally { setPending(false); }
  }

  return <section className="language-journey-entry" aria-labelledby="language-entry-title">
    <h2 id="language-entry-title">اسألني سؤال</h2>
    <CompanionMessage scene="journey-entry" state={current.selected ? 'prompt' : 'explain'}
      message={current.selected ? current.afterQuestion : current.intro} avatar={avatar} />
    {current.selected ? <p className="language-entry-selected" aria-live="polite">سؤالك: <bdi>{current.selected.question}</bdi></p> :
      <div className="language-entry-questions" role="group" aria-label="اختر سؤالًا تعليميًا">
        {current.questions.map(item => <button type="button" key={item.id} className="secondary"
          disabled={busy || pending} aria-pressed={selected === item.id} onClick={() => void choose(item.id)}>
          {item.question}
        </button>)}
      </div>}
    {error && <p role="alert">{error}</p>}
  </section>;
}

export function LanguageFinal({ initial, journey, avatar, send, selectStarter, close, toDetective, cue }: {
  initial: FinalState;
  journey: JourneyState;
  avatar: ReactNode;
  send: (command: string, value?: string) => Promise<FinalState>;
  selectStarter: (id: string) => Promise<JourneyState>;
  close: () => void;
  toDetective: () => void;
  cue: (value: Cue) => void;
}) {
  const [state, setState] = useState(initial);
  const [choice, setChoice] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const pending = useRef(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const [journeyState, setJourneyState] = useState(journey);
  const starter = state.starter ?? journeyState.selected;
  const question = state.question;

  useEffect(() => { setJourneyState(journey); }, [journey]);
  useEffect(() => { heading.current?.focus({ preventScroll: true }); }, [state.index, question?.number]);

  async function run(command: string, value?: string) {
    if (pending.current) return;
    pending.current = true; setBusy(true); setError('');
    try {
      const next = await send(command, value);
      setState(next);
      if (command === 'answer') setChoice('');
      if (command === 'next') cue('challenge');
      if (next.complete && !state.complete) cue('celebrate');
    } catch (issue) { setError((issue as Error).message || 'تعذّر الحفظ. حاول مرة ثانية.'); }
    finally { setBusy(false); pending.current = false; }
  }

  async function chooseStarter(id: string) {
    if (busy || pending.current) return;
    pending.current = true; setBusy(true); setError('');
    try {
      const saved = await selectStarter(id);
      setJourneyState(saved);
      setState(await send('resume'));
    } catch (issue) { setError((issue as Error).message || 'ما قدرنا نحفظ سؤالك. حاول مرة ثانية.'); }
    finally { setBusy(false); pending.current = false; }
  }

  const button = (label: string, action: () => void, disabled = false, primary = false) =>
    <button type="button" className={primary ? 'primary' : 'secondary'} disabled={busy || disabled} onClick={action}>{label}</button>;

  return <section className="pixel-lab vision-lesson language-lesson language-final" dir="rtl" lang="ar" aria-label="الحين عرفت سري!">
    <button className="secondary final-exit" disabled={busy} onClick={close}>رجوع إلى العالم</button>
    <ol className="vision-stepper" aria-label="محطة التحدي">
      <li aria-current={state.index < 2 ? 'step' : undefined}><span className="language-step">١</span></li>
      <li aria-current={state.complete ? undefined : state.index === 1 ? 'step' : undefined}><span className="language-step">٢</span></li>
    </ol>
    <h2 ref={heading} tabIndex={-1}>{state.complete ? 'خلصت رحلة اللغة!' : state.index === 1 ? `تحدي ${question?.number ?? 1} من 4` : state.steps[0]?.title}</h2>
    {error && <p role="alert">{error}</p>}

    {state.index === 0 && <div className="final-panel">
      <CompanionMessage scene="final-intro" message={state.steps[0]?.dialogue ?? 'تتذكر سؤالك في بداية الرحلة؟ ورّني وش اكتشفت عن طريقة كلامي معك!'}
        avatar={avatar} state="prompt" />
      {starter ? <p className="language-entry-selected">سؤالك الأول: <bdi>{starter.question}</bdi></p> : <>
        <p>اختر سؤالًا نرجع له في نهاية الرحلة:</p>
        <div className="language-entry-questions" role="group" aria-label="اختر سؤالًا تعليميًا">
          {(state.starterQuestions.length ? state.starterQuestions : journeyState.questions).map(item =>
            <button type="button" key={item.id} className="secondary" disabled={busy}
              onClick={() => void chooseStarter(item.id)}>{item.question}</button>)}
        </div>
      </>}
      {state.reviewNeeded && <p className="final-review" role="status">ما توفرت أسئلة جديدة هالمرة. نحتاج نراجعها قبل ما نعيد التحدي.</p>}
      {button('ابدأ التحديات', () => void run('next'), !starter || state.reviewNeeded, true)}
    </div>}

    {state.index === 1 && <div className="final-panel">
      {state.reviewNeeded || !question ? <>
        <CompanionMessage scene="final-review" message="ما توفرت أسئلة جديدة هالمرة. نحتاج نراجعها قبل ما نعيد التحدي." avatar={avatar} state="prompt" />
        <p className="final-review" role="status">ما راح نكرر سؤالًا سبق وظهر لك.</p>
      </> : <>
        <p className="final-strand">{question.strandTitle}</p>
        <fieldset className="final-question">
          <legend><bdi>{question.number} من {question.total}</bdi></legend>
          <CompanionMessage scene={`challenge-${question.strand}`} message={question.prompt} avatar={avatar} state="prompt" />
          <div className="final-options">
            {question.options.map(option => <label className="language-choice final-option" key={option.id}>
              <input type="radio" name={`ll05-${state.run}-${question.number}`} value={option.id} checked={choice === option.id}
                disabled={busy} onChange={() => setChoice(option.id)} />
              {option.assetId && <img src={libraryCover(option.assetId)} alt="" />}
              <span>{option.text}</span>
            </label>)}
          </div>
          {button('أؤكد إجابتي', () => void run('answer', choice), !choice, true)}
        </fieldset>
      </>}
    </div>}

    {state.complete && <div className="final-panel final-complete">
      <CompanionMessage scene="final-complete" message={state.closing} avatar={avatar} state="completion" />
      {state.starter && <>
        <div className="language-entry-selected">سؤالك الأول: <bdi>{state.starter.question}</bdi></div>
        {state.starter.answer && <article className="final-authored-answer">
          <h3>{state.starter.answerLabel ?? 'إجابة تعليمية جاهزة'}</h3>
          <p>{state.starter.answer}</p>
        </article>}
      </>}
      <div className="final-celebration" aria-label="احتفالية إكمال">
        <span aria-hidden="true">✦</span><h3>{state.award}</h3>
        <p>أنهيت المهمة! هذي احتفالية إكمال، مو نتيجة إتقان.</p>
      </div>
      <CompanionMessage scene="ai-detective-bridge" message={state.bridge} avatar={avatar} state="prompt" />
      {button('إلى عالم المحقق الذكي', toDetective, false, true)}
    </div>}
  </section>;
}
