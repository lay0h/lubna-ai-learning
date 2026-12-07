import { useEffect, useRef, useState, type ReactNode } from 'react';
import { CompanionMessage } from './companion-message';
import './language-reply.css';

type Step = { id: string; title: string; dialogue: string };
type Question = { number: number; total: number; prompt: string; options: { id: string; text: string }[] };
type Bar = { word: string; strength: number; accessibleDescription: string };

export type ReplyState = {
  experience: 'll04-reply';
  version: string;
  index: number;
  revision: number;
  complete: boolean;
  mastery: null;
  closing: string;
  steps: Step[];
  roundNumber?: number;
  roundCount?: number;
  bookTitle?: string;
  seed?: string;
  options?: string[];
  selected?: string | null;
  ready?: boolean;
  canRoundNext?: boolean;
  selectedBook?: string;
  books?: { id: string; title: string }[];
  history?: string;
  bars?: Bar[];
  questionText?: string;
  initialFragment?: string;
  replyTokens?: string[];
  stopReason?: string | null;
  stopMessage?: string | null;
  canContinue?: boolean;
  reviewNeeded?: boolean;
  question?: Question;
};

type Cue = 'challenge' | 'encourage' | 'celebrate';

export function LanguageReply({ initial, avatar, send, close, cue }: {
  initial: ReplyState;
  avatar: ReactNode;
  send: (command: string, value?: string) => Promise<ReplyState>;
  close: () => void;
  cue: (value: Cue) => void;
}) {
  const [state, setState] = useState(initial);
  const [choice, setChoice] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const heading = useRef<HTMLHeadingElement>(null);
  const pending = useRef(false);
  const step = state.steps[state.index];

  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
  }, [state.index, state.roundNumber, state.question?.number, state.complete]);

  async function run(command: string, value?: string) {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError('');
    try {
      const next = await send(command, value);
      setState(next);
      if (command === 'answer') setChoice('');
      if (command === 'guess' || command === 'reply-next') cue('encourage');
      if (next.complete && !state.complete) cue('celebrate');
    } catch (issue) {
      setError((issue as Error).message || 'ما ضبطت المحاولة. حاول مرة ثانية.');
    } finally {
      setBusy(false);
      pending.current = false;
    }
  }

  const button = (label: string, action: () => void, disabled = false, className = 'secondary') =>
    <button type="button" className={className} disabled={busy || disabled} onClick={action}>{label}</button>;

  return <section className="pixel-lab vision-lesson language-lesson language-reply" lang="ar" dir="rtl" aria-label="كيف أرد عليك؟">
    <button type="button" className="secondary reply-exit" disabled={busy} onClick={close}>رجوع إلى العالم</button>
    <ol className="vision-stepper reply-stepper" aria-label="خطوات الدرس">
      {state.steps.map((item, index) => <li key={item.id} aria-current={state.index === index ? 'step' : undefined}>
        <span className="language-step" aria-label={item.title}>{index + 1}</span>
      </li>)}
    </ol>
    <h2 ref={heading} tabIndex={-1}>{step?.title ?? 'خلصت التجربة!'}</h2>
    <CompanionMessage scene={step?.id ?? 'complete'} message={step?.dialogue ?? state.closing}
      avatar={avatar} state={state.complete ? 'completion' : 'prompt'} />
    {error && <p role="alert">{error}</p>}

    {state.complete ? <div className="reply-panel reply-complete">
      <p>ما فيه درجة أو مهارة تنفتح من هالتجربة. شكرًا لأنك جرّبت!</p>
      {button('ابدأ جولة جديدة', () => void run('restart'), false, 'secondary')}
    </div> : <div className="reply-panel">
      {state.index === 0 && <div className="reply-guess">
        <p className="reply-kicker">الجولة <bdi>{state.roundNumber} من {state.roundCount}</bdi> · {state.bookTitle}</p>
        <p className="reply-seed"><bdi>{state.seed}</bdi> <span aria-hidden="true">…</span></p>
        <p className="reply-note">اختر كلمة شفناها بعد هالبداية في أمثلة الكتاب.</p>
        <div className="reply-options" role="group" aria-label="تكملة الكلام">
          {state.options?.map(option => <button key={option} type="button" className="secondary"
            aria-pressed={state.selected === option} disabled={busy}
            onClick={() => void run('guess', option)}><bdi>{option}</bdi></button>)}
        </div>
        {state.selected && <p className="reply-feedback" role="status">
          حلو! هذي تكملة شفناها فعلًا. وممكن تكون فيه تكملات ثانية بعد.
        </p>}
        {state.canRoundNext && button('الجولة التالية', () => void run('round-next'), !state.selected, 'primary')}
      </div>}

      {state.index === 1 && <div className="reply-counts">
        <p className="reply-note">نبدأ بكلمة «<bdi>{state.history}</bdi>». بدّل الكتاب وشوف كيف تتغيّر الكلمات اللي لقيناها.</p>
        <div className="reply-books" role="group" aria-label="اختر كتابًا للمقارنة">
          {state.books?.map(book => <button key={book.id} type="button" className="secondary"
            data-book={book.id} aria-pressed={state.selectedBook === book.id}
            disabled={busy || state.selectedBook === book.id} onClick={() => void run('switch-book', book.id)}>
            {book.title}
          </button>)}
        </div>
        <div className="reply-bars" aria-label="تكملات ظهرت في أمثلة الكتاب">
          {state.bars?.map(item => <div className="reply-bar-row" key={item.word}>
            <span className="reply-bar-word"><bdi>{item.word}</bdi></span>
            <span className="reply-bar-track" aria-hidden="true">
              <span className="reply-bar-fill" style={{ width: `${Math.max(8, item.strength * 100)}%` }} />
            </span>
            <span className="reply-sr-only">{item.word}: {item.accessibleDescription}</span>
          </div>)}
        </div>
        <p className="reply-note">الشريط الأطول يعني إن الكلمة ظهرت أكثر في أمثلة هالكتاب، مو إنها صح دايم.</p>
      </div>}

      {state.index === 2 && <div className="reply-generate">
        <p className="reply-question"><bdi>{state.questionText}</bdi></p>
        <p className="reply-note">بداية جاهزة من لَبِنة:</p>
        <div className="reply-line" aria-live="polite" aria-label="الكلام اللي تكوّن حتى الآن">
          {state.replyTokens?.map((word, index) => <span className={index < 2 ? 'reply-token initial' : 'reply-token'} key={`${index}-${word}`}><bdi>{word}</bdi></span>)}
          {state.canContinue && <span className="reply-ellipsis" aria-hidden="true">…</span>}
        </div>
        {state.stopMessage && <p className="reply-feedback" role="status">{state.stopMessage}</p>}
        <div className="reply-actions">
          {button('أضف الكلمة الجاية', () => void run('reply-next'), !state.canContinue, 'primary')}
          {button('من جديد', () => void run('reply-reset'), false, 'secondary')}
        </div>
        <p className="reply-note">هذي تجربة مبسّطة من كتاب البحر، مو جواب مباشر على السؤال. المساعدات الحقيقية ممكن تتوقع أجزاء أصغر من الكلمة بعد.</p>
      </div>}

      {state.index === 3 && <div className="reply-challenge">
        {state.reviewNeeded && <p role="status">ما لقينا أسئلة جديدة لهالجولة. نحتاج نراجعها قبل ما نبدأ تحديًا ثانيًا.</p>}
        {state.question && <fieldset key={state.question.number}>
          <legend>السؤال <bdi>{state.question.number} من {state.question.total}</bdi></legend>
          <h3>{state.question.prompt}</h3>
          <div className="reply-assessment-options">
            {state.question.options.map(option => <label className="language-choice" key={option.id}>
              <input type="radio" name="ll04-answer" value={option.id} disabled={busy}
                checked={choice === option.id} onChange={() => setChoice(option.id)} /> {option.text}
            </label>)}
          </div>
          {button('أرسل إجابتي', () => void run('answer', choice), !choice, 'primary')}
        </fieldset>}
      </div>}
    </div>}

    {!state.complete && <nav className="pager reply-pager" aria-label="التنقّل داخل الدرس">
      {state.index > 0 && button('السابق', () => void run('back'))}
      {state.index === 0 && state.roundNumber === state.roundCount && button('التالي', () => void run('next'), !state.ready, 'primary')}
      {state.index === 1 && button('التالي', () => void run('next'), !state.ready, 'primary')}
      {state.index === 2 && button('التالي', () => void run('next'), !state.ready, 'primary')}
    </nav>}
  </section>;
}
