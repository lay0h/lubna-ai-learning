import { type ReactNode, useEffect, useRef, useState } from 'react';
import { CompanionMessage } from './companion-message';
import { LessonProgress } from './lesson-progress';
import { LessonContinue, LessonIntro } from './lesson-flow';
import './language-library.css';

type Book = { id: string; title: string };
type Sentence = { id: string; text: string };
type Word = { word: string; count: number };
type Comparison = { words: string[]; word?: string; cards: (Book & { count: number; neighbors: Word[]; sentences: Sentence[] })[] };
export type LibraryState = {
  index: number; complete: boolean; closing: string;
  steps: { id: string; title: string; dialogue: string }[];
  books?: Book[]; selected?: string; reader?: Sentence[];
  words?: Word[]; activeWord?: string; related?: Word[]; evidence?: Sentence[];
  prediction?: string; comparison?: Comparison; bridge?: string;
  question?: { number: number; prompt: string; options: { id: string; text: string }[] };
  reviewNeeded?: boolean;
};

import { libraryCover } from './library-covers';

function Sentences({ rows }: { rows: Sentence[] }) {
  return <ul className="library-sentences">{rows.map(row => <li key={row.id}>{row.text}</li>)}</ul>;
}

export function LanguageLibrary({ initial, avatar, send }: {
  initial: LibraryState;
  avatar: ReactNode;
  send: (command: string, value?: string) => Promise<LibraryState>;
}) {
  const [state, setState] = useState(initial);
  const [started, setStarted] = useState(initial.index > 0 || initial.complete || !!initial.selected);
  const [answer, setAnswer] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const pending = useRef(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const scene = state.steps[state.index];
  const comparison = state.comparison;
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
    finally { setBusy(false); pending.current = false; }
  }

  const enabled = [Boolean(state.selected), Boolean(state.activeWord), Boolean(state.activeWord), Boolean(comparison?.cards.length)];

  return <section dir="rtl" lang="ar" className="pixel-lab vision-lesson language-lesson language-library" aria-label="كيف تعلمت الكلام؟">
    <LessonProgress current={state.index + 1} total={state.steps.length} />
    <CompanionMessage scene={scene?.id ?? 'complete'} message={scene?.dialogue ?? state.closing} avatar={avatar}
      state={state.complete ? 'completion' : 'prompt'} />
    <h2 ref={heading} className="lesson-title" tabIndex={-1}>{scene?.title ?? 'خلصت التجربة!'}</h2>
    {error && <p role="alert">{error}</p>}
    <LessonIntro started={started} start={() => setStarted(true)}>ودّي أعرف!</LessonIntro>
    {started && <>
    <div className="language-interaction">
      {state.index === 0 && <>
        <div className="library-shelf" aria-label="كتب المكتبة">
          {state.books?.map(book => <button type="button" key={book.id} disabled={busy} aria-pressed={state.selected === book.id}
            onClick={() => void run('choose', book.id)}>
            <img src={libraryCover(book.id)} alt="" />
            <span>{book.title}</span>
          </button>)}
        </div>
        {state.reader && <article className="library-reader">
          <h3>{state.books?.find(book => book.id === state.selected)?.title}</h3>
          <Sentences rows={state.reader} />
        </article>}
      </>}
      {(state.index === 1 || state.index === 2) && <>
        {state.index === 1 && <p>الكلمة الأكبر تكررت أكثر. أخفينا كلمات مثل «في» و«من» من القائمة، وهي موجودة في الكتاب.</p>}
        {state.index === 2 && <p>نعدّ الجمل اللي ظهرت فيها الكلمتان مع بعض.</p>}
        <div className="language-tiles">
          {state.words?.map(term => <button className="secondary" key={term.word} disabled={busy}
            aria-pressed={state.activeWord === term.word} onClick={() => void run('word', term.word)}>
            <span className={term.count > 2 && state.index === 1 ? 'library-word-large' : undefined}>{term.word}</span>
            {state.index === 1 && <> · <bdi>{term.count}</bdi></>}
          </button>)}
        </div>
        {state.related && (state.related.length ? <div className="language-tiles" aria-label="الكلمات اللي تجي معها">
          {state.related.map(term => <button className="secondary" key={term.word} disabled={busy}
            onClick={() => void run('neighbor', term.word)}>{term.word} · <bdi>{term.count}</bdi></button>)}
        </div> : <p>ما لقينا كلمة ثانية تجي معها من الكلمات اللي نعرضها. جرّب كلمة ثانية.</p>)}
        {state.evidence && <Sentences rows={state.evidence} />}
      </>}
      {state.index === 3 && <>
        <div className="language-tiles" aria-label="توقعك">
          {Object.entries({ change: 'أتوقع تتغيّر', same: 'أتوقع تبقى نفسها', unsure: 'ماني متأكد' }).map(([id, text]) =>
            <button key={id} className="secondary" disabled={busy} aria-pressed={state.prediction === id}
              onClick={() => void run('predict', id)}>{text}</button>)}
        </div>
        {state.prediction && <>
          <label>اختر الكتاب الثاني <select value="" disabled={busy} onChange={event => void run('compare', event.target.value)}>
            <option value="" disabled>اختر كتابًا</option>
            {state.books?.filter(book => book.id !== state.selected).map(book => <option key={book.id} value={book.id}>{book.title}</option>)}
          </select></label>
          <button className="secondary library-guided" disabled={busy} onClick={() => void run('guided')}>جرّب مثال «نجم»</button>
        </>}
        {comparison && (comparison.cards.length ? <>
          <label>الكلمة المشتركة <select value={comparison.word} disabled={busy} onChange={event => void run('compare-word', event.target.value)}>
            {comparison.words.map(word => <option key={word} value={word}>{word}</option>)}
          </select></label>
          <div className="library-comparison">
            {comparison.cards.map(card => <article key={card.id}><h3>{card.title}</h3>
              <p>مرات ظهور «{comparison.word}» <bdi>{card.count}</bdi></p>
              <ul>{card.neighbors.map(term => <li key={term.word}>{term.word} · <bdi>{term.count}</bdi></li>)}</ul>
              <Sentences rows={card.sentences} />
            </article>)}
          </div>
          <p>{state.bridge}</p>
        </> : <p>ما لقينا كلمة مشتركة من الكلمات اللي نعرضها. اختر كتابًا ثانيًا أو جرّب مثال «نجم».</p>)}
      </>}
      {state.reviewNeeded && <p role="status">تحتاج الجولة الجديدة أسئلة جديدة من المعلّم.</p>}
      {state.question && <fieldset key={state.question.number}>
        <h3 className="lesson-question">{state.question.prompt}</h3>
        {state.question.options.map(option => <label className="language-choice" key={option.id}>
          <input type="radio" name="ll02-answer" disabled={busy} checked={answer === option.id}
            onChange={() => setAnswer(option.id)} /> {option.text}
        </label>)}
        <button className="primary" disabled={busy || !answer} onClick={() => void run('answer', answer)}>كمّل!</button>
      </fieldset>}
    </div>
    {state.index < 4 && <LessonContinue disabled={busy || !enabled[state.index]} onClick={() => void run('next')} />}
    </>}
  </section>;
}
