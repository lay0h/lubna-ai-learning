import { type ReactNode, useEffect, useRef, useState } from 'react';
import { CompanionMessage } from './companion-message';
import { libraryCover } from './library-covers';
import './language-context.css';

type Example = { id: string; sentence: string; meaning?: string; bookId?: string; bookTitle?: string };
export type ContextState = {
  kind: 'context';
  index: number; complete: boolean; closing: string;
  steps: { id: string; title_ar: string; dialogue_ar: string }[];
  choices?: { id: string; word: string }[]; card?: string;
  word?: string; examples?: Example[]; active?: string;
  spans?: { id?: string; text: string }[]; selectedClue?: string;
  feedback?: 'authored' | 'reflect'; hinted?: boolean; ready?: boolean;
  prediction?: string; switched?: boolean; bridge?: string;
  ambiguous?: string; clarification?: string; questionText?: string;
  question?: { number: number; prompt: string; options: { id: string; text: string }[] };
  reviewNeeded?: boolean;
};

export function LanguageContext({ initial, avatar, send, close }: {
  initial: ContextState;
  avatar: ReactNode;
  send: (command: string, value?: string) => Promise<ContextState>;
  close: () => void;
}) {
  const [state, setState] = useState(initial);
  const [answer, setAnswer] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const pending = useRef(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const scene = state.steps[state.index];
  const chosenExample = state.examples?.find(example => example.id === state.active);
  useEffect(() => { heading.current?.focus({ preventScroll: true }); }, [state.index, state.question?.number]);

  async function run(command: string, value?: string) {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError('');
    try {
      setState(await send(command, value));
      if (command === 'answer') setAnswer('');
    } catch (issue) { setError((issue as Error).message); }
    finally { pending.current = false; setBusy(false); }
  }

  return <section className="pixel-lab vision-lesson language-lesson language-context" dir="rtl" lang="ar" aria-label="كيف أعرف وش تقصد؟">
    <button className="secondary" disabled={busy} onClick={close}>رجوع إلى العالم</button>
    <ol className="vision-stepper" aria-label="خطوات الدرس">{state.steps.map((item, index) =>
      <li key={item.id} aria-current={state.index === index ? 'step' : undefined}>
        <span className="language-step" aria-label={item.title_ar}>{index + 1}</span>
      </li>)}</ol>
    <h2 ref={heading} tabIndex={-1}>{scene?.title_ar ?? 'خلصت التجربة!'}</h2>
    <CompanionMessage scene={scene?.id ?? 'complete'} message={scene?.dialogue_ar ?? state.closing} avatar={avatar}
      state={state.complete ? 'completion' : 'prompt'} />
    {error && <p role="alert">{error}</p>}
    <div className="language-interaction">
      {state.choices && <label className="context-select">اختر كلمة
        <select value={state.card} disabled={busy} onChange={event => void run('card', event.target.value)}>
          {state.choices.map(item => <option key={item.id} value={item.id}>{item.word}</option>)}
        </select>
      </label>}
      {state.index === 0 && <div className="context-pair">
        {state.examples?.map(example => <article key={example.id}>
          <div className="context-book">
            {example.bookId && <img src={libraryCover(example.bookId)} alt="" />}
            <div><h3>{example.bookTitle}</h3><p>{example.sentence}</p></div>
          </div>
          <button className="secondary" disabled={busy || Boolean(example.meaning)}
            onClick={() => void run('inspect', example.id)}>وش معنى «{state.word}» هنا؟</button>
          <p aria-live="polite">{example.meaning}</p>
        </article>)}
        {state.ready && <p>الكلمة نفسها، والكلام اللي حولها ساعدنا نعرف معناها.</p>}
      </div>}
      {state.index === 1 && <>
        <div className="language-tiles" aria-label="اختيار الجملة">
          {state.examples?.map((example, index) => <button className="secondary" key={example.id}
            aria-pressed={state.active === example.id} disabled={busy} onClick={() => void run('example', example.id)}>
            الجملة <bdi>{index + 1}</bdi>
          </button>)}
        </div>
        <div className="context-spans" aria-label="اختر دليلك">
          {state.spans?.map((span, index) => span.id ? <button className="secondary" key={span.id}
            aria-pressed={span.id === state.selectedClue} disabled={busy} onClick={() => void run('clue', span.id)}>
            {span.text}
          </button> : <span key={index}>{span.text}</span>)}
        </div>
        <button className="secondary" disabled={busy || state.hinted} onClick={() => void run('hint')}>عطني تلميح</button>
        {state.hinted && <p>دور على كلمة أو عبارة توضّح المكان أو وش صار في الجملة.</p>}
        <p aria-live="polite">{state.feedback === 'authored' ? 'حلو! هذي الكلمات تساعدنا نعرف المقصود.' :
          state.feedback === 'reflect' ? 'كيف تساعدك هالكلمة تعرف المقصود؟ تقدر تشوف دليل ثاني بعد.' : ''}</p>
      </>}
      {state.index === 2 && <>
        <p className="context-sentence">{chosenExample?.sentence}</p>
        <div className="language-tiles" aria-label="توقعك">
          {Object.entries({ same: 'أتوقع يبقى نفسه', different: 'أتوقع يتغيّر', unsure: 'ماني متأكد' }).map(([id, label]) =>
            <button className="secondary" key={id} disabled={busy} aria-pressed={state.prediction === id}
              onClick={() => void run('predict', id)}>{label}</button>)}
        </div>
        <button className="primary" disabled={busy || !state.prediction}
          onClick={() => void run('switch', state.examples?.find(example => example.id !== state.active)?.id)}>
          بدّل الجملة
        </button>
        {state.switched && <>
          <div className="context-pair" aria-live="polite">{state.examples?.map(example => <article key={example.id}>
            <p>{example.sentence}</p><strong>{example.meaning}</strong>
          </article>)}</div><p>{state.bridge}</p>
        </>}
      </>}
      {state.index === 3 && <>
        <p className="context-sentence">{state.ambiguous}</p>
        <div className="language-tiles">
          <button className="secondary" disabled={busy} aria-pressed={state.clarification === 'ask'}
            onClick={() => void run('clarify', 'ask')}>أسأل وش يقصد</button>
          <button className="secondary" disabled={busy} aria-pressed={state.clarification === 'guess'}
            onClick={() => void run('clarify', 'guess')}>أخمّن</button>
        </div>
        {state.questionText && <>
          <p aria-live="polite">إذا الكلام ما وضّح المعنى، ممكن نسأل: «{state.questionText}»</p>
          <div className="context-pair">{state.examples?.map(example => <article key={example.id}>
            <p>{example.sentence}</p><strong>{example.meaning}</strong>
          </article>)}</div>
        </>}
      </>}
      {state.reviewNeeded && <p role="status">تحتاج الجولة الجديدة أسئلة جديدة من المعلّم.</p>}
      {state.question && <fieldset key={state.question.number}>
        <legend>السؤال <bdi>{state.question.number} / 4</bdi></legend><h3>{state.question.prompt}</h3>
        {state.question.options.map(option => <label className="language-choice" key={option.id}>
          <input type="radio" name="ll03-answer" disabled={busy} checked={answer === option.id}
            onChange={() => setAnswer(option.id)} /> {option.text}
        </label>)}
        <button className="primary" disabled={busy || !answer} onClick={() => void run('answer', answer)}>أرسل إجابتي</button>
      </fieldset>}
      {state.complete && <button className="secondary" disabled={busy} onClick={() => void run('restart')}>ابدأ جولة جديدة</button>}
    </div>
    {state.index < 4 && <nav className="pager" aria-label="التنقّل داخل الدرس">
      {state.index > 0 && <button className="secondary" disabled={busy} onClick={() => void run('back')}>السابق</button>}
      <button className="primary" disabled={busy || !state.ready} onClick={() => void run('next')}>التالي</button>
    </nav>}
  </section>;
}
