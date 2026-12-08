import { type ReactNode, useEffect, useRef, useState } from 'react';
import { CompanionMessage } from './companion-message';
import { LessonProgress } from './lesson-progress';
import { LessonContinue, LessonIntro } from './lesson-flow';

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

export function LanguageLesson({ initial, avatar, send }: {
  initial: LanguageState;
  avatar: ReactNode;
  send: (command: string, value?: string) => Promise<LanguageState>;
}) {
  const [state, setState] = useState(initial);
  const [started, setStarted] = useState(initial.index > 0 || initial.complete || !!initial.sentence);
  const [selection, setSelection] = useState<number[]>([]);
  const [option, setOption] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const heading = useRef<HTMLHeadingElement>(null);
  const scene = state.scenes[state.index];
  const ready = [state.sentence, state.words, state.tokens, typeof state.orderFeedback === 'boolean'];
  const dialogue = state.index === 1
    ? 'عشان أبدأ أفهم كلامك، أول شيء أسويه هو إني أقسّم الجملة إلى أجزاء صغيرة. خلنا نجرب نفصل الكلمات عند المسافات!'
    : state.index === 2
      ? 'فصلنا الجملة إلى كلمات. الحين بجرّب أقسّم الكلام بطريقة ثانية. ممكن تبقى كلمة كاملة، وممكن تطلع منها قطع أصغر.'
      : scene?.companion_ar ?? state.closing;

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
    <LessonProgress current={state.index + 1} total={state.scenes.length} />
    <CompanionMessage scene={scene?.id ?? 'complete'} message={dialogue}
      avatar={avatar} state={state.complete ? 'completion' : 'prompt'} />
    <h2 ref={heading} className="lesson-title" tabIndex={-1}>{scene?.title_ar ?? 'خلصت التجربة!'}</h2>
    {error && <p role="alert">{error}</p>}
    <LessonIntro started={started} start={() => setStarted(true)}>ودّي أعرف!</LessonIntro>
    {started && <>
    <div className="language-interaction">
      {state.index === 0 && <>
        <h3>{state.personalized ? 'اختر جملة من اهتماماتك' : 'اختر جملة نجرّبها مع بعض'}</h3>
        <div className="language-tiles">{state.choices?.map(sentence => <button type="button" className="secondary"
          key={sentence.id} aria-pressed={sentence.id === state.sentence?.id} disabled={busy}
          onClick={() => void command('choose', sentence.id)}>{sentence.text_ar}</button>)}</div>
      </>}
      {state.index === 1 && <>
        <p className="language-text">{state.sentence?.text_ar}</p>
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
        <p aria-live="polite">{state.orderFeedback === false ? 'لما نبدّل ترتيب الكلمات، ممكن يتغيّر المعنى أو تصير الجملة مو واضحة.' :
          state.orders?.length === 2 ? 'تغيّر مين صار في المكان لما بدّلنا الكلمتين!' : state.orderFeedback ? 'حلو! جرّب ترتيبًا ثانيًا.' : ''}</p>
        {state.orders?.map(order => <p key={order.join('')}>{order.map(position => state.order!.tiles[position]).join(' ')}</p>)}
      </>}
      {state.reviewNeeded && <p role="status">تحتاج الجولة الجديدة أسئلة جديدة من المعلّم.</p>}
      {state.question && <fieldset key={state.question.number}>
        <h3 className="lesson-question">{state.question.prompt}</h3>
        {state.question.options.map(choice => <label className="language-choice" key={choice.id}>
          <input type="radio" name="ll01-answer" checked={option === choice.id} disabled={busy}
            onChange={() => setOption(choice.id)} /> {choice.text}
        </label>)}
        <button type="button" className="primary" disabled={busy || !option}
          onClick={() => void command('answer', option)}>كمّل!</button>
      </fieldset>}
    </div>
    {state.index < 4 && <LessonContinue disabled={busy || !ready[state.index]} onClick={() => void command('next')} />}
    </>}
  </section>;
}
