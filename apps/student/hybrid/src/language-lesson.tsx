import { type ReactNode, useEffect, useRef, useState } from 'react';
import { CompanionMessage } from './companion-message';

type Sentence = { id: string; text_ar: string; interest_ar: string };
export type LanguageState = {
  index: number;
  scenes: { id: string; title_ar: string; companion_ar: string }[];
  sentence?: Sentence;
  choices?: Sentence[];
  personalized?: boolean;
  words?: string[];
  tokens?: { ids: number[]; pieces: string[]; decoded: string };
  order?: { tiles: string[]; prompt_ar: string };
  orders?: number[][];
  orderFeedback?: boolean | null;
  question?: { number: number; prompt: string; options: { id: string; text: string }[] };
  reviewNeeded?: boolean;
  complete: boolean;
  closing: string;
};

export function LanguageLesson({ initial, avatar, send, close }: {
  initial: LanguageState;
  avatar: ReactNode;
  send: (command: string, value?: string) => Promise<LanguageState>;
  close: () => void;
}) {
  const [state, setState] = useState(initial);
  const [selection, setSelection] = useState<number[]>([]);
  const [option, setOption] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const heading = useRef<HTMLHeadingElement>(null);
  const scene = state.scenes[state.index];
  const ready = [state.sentence, state.words, state.tokens, state.orders?.length === 2];

  useEffect(() => { heading.current?.focus({ preventScroll: true }); }, [state.index, state.question?.number]);

  async function command(name: string, value?: string) {
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      setState(await send(name, value));
      if (name === 'answer') setOption('');
      if (name === 'order' || name === 'back' || name === 'next') setSelection([]);
    } catch (issue) { setError(name === 'tokenize' ? 'تعذّر تشغيل مجزّئ الكلمات الآن. حاول مرة ثانية.' : (issue as Error).message); }
    finally { setBusy(false); }
  }

  return <section className="pixel-lab vision-lesson language-lesson" lang="ar" dir="rtl" aria-label="كيف أقرأ كلامك؟">
    <button type="button" className="secondary" disabled={busy} onClick={close}>رجوع إلى العالم</button>
    <ol className="vision-stepper" aria-label="خطوات الدرس">
      {state.scenes.map((step, index) => <li key={step.id} aria-current={index === state.index ? 'step' : undefined}>
        <span className="language-step" aria-label={step.title_ar}>{index + 1}</span>
      </li>)}
    </ol>
    <h2 ref={heading} tabIndex={-1}>{scene?.title_ar ?? 'خلصت التجربة!'}</h2>
    <CompanionMessage scene={scene?.id ?? 'complete'} message={scene?.companion_ar ?? state.closing}
      avatar={avatar} state={state.complete ? 'completion' : 'prompt'} />
    {error && <p role="alert">{error}</p>}
    <div className="language-interaction">
      {state.index === 0 && <>
        <h3>{state.personalized ? 'اختر جملة من اهتماماتك' : 'اختر جملة نجرّبها مع بعض'}</h3>
        <div className="language-tiles">{state.choices?.map(sentence => <button type="button" className="secondary"
          key={sentence.id} aria-pressed={sentence.id === state.sentence?.id} disabled={busy}
          onClick={() => void command('choose', sentence.id)}>{sentence.text_ar}</button>)}</div>
      </>}
      {state.index === 1 && <>
        <p className="language-text">{state.sentence?.text_ar}</p>
        <p>نفصل الكلمات عند المسافات في هذي التجربة.</p>
        <button className="primary" disabled={busy} onClick={() => void command('split')}>قسّم الجملة</button>
        {state.words && <div aria-live="polite">
          <p>عدد الكلمات <bdi>{state.words.length}</bdi></p>
          <ol className="language-tiles">{state.words.map((word, index) => <li key={index}>{word}</li>)}</ol>
        </div>}
      </>}
      {state.index === 2 && <>
        <p className="language-text">{state.sentence?.text_ar}</p>
        <p>هذي أداة للتجربة. الأداة اللي أستخدمها في المحادثة ممكن تقسّم الكلام بطريقة ثانية.</p>
        <button className="primary" disabled={busy} onClick={() => void command('tokenize')}>اعرض الأجزاء</button>
        {state.tokens && <>
          <p>العلامة <bdi>▁</bdi> تعني بداية النص أو مكان مسافة. هي علامة صغيرة، وليست حرفًا.</p>
          <ol className="language-tiles" aria-label="الأجزاء بالترتيب">
            {state.tokens.pieces.map((piece, index) => <li key={index}>
              {piece.startsWith('▁') && <small aria-label="علامة بداية">▏</small>}
              {piece.replace(/^▁/, '') || 'حدّ'}
            </li>)}
          </ol>
          {state.tokens.pieces.some(piece => /^<0x/.test(piece)) && <p>بعض الوحدات تمثّل بايتات من النص.</p>}
          <details><summary>أرقام الأجزاء</summary><bdi dir="ltr">{state.tokens.ids.join(' · ')}</bdi><p>أداة التجربة <bdi>SentencePiece BPE</bdi></p></details>
          <p>بعد جمع الأجزاء <strong>{state.tokens.decoded}</strong></p>
        </>}
      </>}
      {state.order && <>
        <p>{state.order.prompt_ar}</p>
        <div className="language-tiles">{state.order.tiles.map((word, position) => <button type="button" className="secondary"
          key={position} disabled={busy || selection.includes(position)}
          onClick={() => setSelection([...selection, position])}>{word}</button>)}</div>
        <ol className="language-tiles" aria-label="ترتيب الكلمات">
          {selection.map(position => <li key={position}><button type="button" className="secondary" disabled={busy}
            aria-label={'أزل ' + state.order!.tiles[position]} onClick={() => setSelection(selection.filter(value => value !== position))}>
            {state.order!.tiles[position]}</button></li>)}
        </ol>
        <button type="button" className="primary" disabled={busy || selection.length !== 3}
          onClick={() => void command('order', selection.join(''))}>تحقّق من الترتيب</button>
        <p aria-live="polite">{state.orderFeedback === false ? 'جرّب ترتيبًا ثانيًا لهذي العلاقة.' :
          state.orders?.length === 2 ? 'تغيّر مين صار في المكان لما بدّلنا الكلمتين!' : state.orderFeedback ? 'حلو! جرّب ترتيبًا ثانيًا.' : ''}</p>
        {state.orders?.map(order => <p key={order.join('')}>{order.map(position => state.order!.tiles[position]).join(' ')}</p>)}
      </>}
      {state.reviewNeeded && <p role="status">تحتاج الجولة الجديدة أسئلة جديدة من المعلّم.</p>}
      {state.question && <fieldset key={state.question.number}>
        <legend>السؤال <bdi>{state.question.number} / 3</bdi></legend>
        <h3>{state.question.prompt}</h3>
        {state.question.options.map(choice => <label className="language-choice" key={choice.id}>
          <input type="radio" name="ll01-answer" checked={option === choice.id} disabled={busy}
            onChange={() => setOption(choice.id)} /> {choice.text}
        </label>)}
        <button type="button" className="primary" disabled={busy || !option}
          onClick={() => void command('answer', option)}>أرسل إجابتي</button>
      </fieldset>}
      {state.complete && <button className="secondary" disabled={busy} onClick={() => void command('restart')}>ابدأ جولة جديدة</button>}
    </div>
    {state.index < 4 && <nav className="pager" aria-label="التنقّل داخل الدرس">
      {state.index > 0 && <button className="secondary" disabled={busy} onClick={() => void command('back')}>السابق</button>}
      <button className="primary" disabled={busy || !ready[state.index]} onClick={() => void command('next')}>التالي</button>
    </nav>}
  </section>;
}
