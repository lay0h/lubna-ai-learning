import { useEffect, useRef, useState } from 'react';
import './ask-labna.css';

export type TutorReply = {
  version: 1;
  answer: string;
  source: { id: string; title: string } | null;
  sources?: { id: string; title: string; reference?: string }[];
  turn_id?: string | null;
  mode?: 'fallback' | 'retrieval' | 'model' | 'rag' | 'active_investigation' | 'independent_assessment';
};

type Turn = { question: string; reply?: TutorReply };

function safeReference(reference?: string) {
  if (!reference) return undefined;
  try {
    const url = new URL(reference);
    if (url.protocol === 'https:' && !url.username && !url.password) return url.href;
  } catch {
    return undefined;
  }
}

export function AskLabna({ ask, disabled, researchRequired = false }: {
  ask: (question: string, previousTurn?: string) => Promise<TutorReply>;
  disabled: boolean;
  researchRequired?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const launcher = useRef<HTMLButtonElement>(null);
  const thread = useRef<HTMLDivElement>(null);
  const sequence = useRef(0);
  const previousTurn = useRef<string | undefined>(undefined);
  const [question, setQuestion] = useState('');
  const [turns, setTurns] = useState<Turn[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (thread.current) thread.current.scrollTop = thread.current.scrollHeight;
  }, [turns, loading, error]);

  function close() {
    sequence.current++;
    previousTurn.current = undefined;
    setTurns([]);
    setQuestion('');
    setError('');
    setLoading(false);
    launcher.current?.focus();
  }

  async function send() {
    const text = question.trim();
    if (loading || disabled || researchRequired || text.length < 2) return;
    const current = ++sequence.current;
    setQuestion('');
    setError('');
    setLoading(true);
    setTurns(history => [...history.slice(-5), { question: text }]);
    try {
      const reply = await ask(text, previousTurn.current);
      if (sequence.current === current) {
        previousTurn.current = reply.turn_id ?? undefined;
        setTurns(history => [...history.slice(0, -1), { question: text, reply }]);
      }
    } catch {
      if (sequence.current === current) {
        setTurns(history => history.slice(0, -1));
        setError('ما قدرت أرد عليك الحين. جرّب مرة ثانية.');
        setQuestion(text);
      }
    } finally {
      if (sequence.current === current) setLoading(false);
    }
  }

  return <>
    <button ref={launcher} className="ask-labna-launcher" type="button" aria-haspopup="dialog"
      aria-controls="ask-labna-dialog" disabled={disabled} onClick={() => dialog.current?.showModal()}>
      <svg aria-hidden="true" width="23" height="23" viewBox="0 0 24 24" fill="none"
        stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M20 10.5a7.5 7.5 0 0 1-7.5 7.5H9l-4 3v-5.5A7.5 7.5 0 1 1 20 10.5Z" />
        <path d="M8.5 10.5h.01m3.5 0h.01m3.5 0h.01" />
      </svg>
      اسأل لَبِنة
    </button>
    <dialog ref={dialog} id="ask-labna-dialog" className="ask-labna-panel" dir="rtl" aria-labelledby="ask-labna-title" onClose={close}
      onKeyDown={event => { if (event.key === 'Escape') event.stopPropagation(); }}>
      <header>
        <h2 id="ask-labna-title">اسأل لَبِنة</h2>
        <button type="button" aria-label="إغلاق" onClick={() => dialog.current?.close()}>×</button>
      </header>
      <div ref={thread} className="ask-labna-thread" role="log" aria-label="المحادثة" aria-live="polite">
        <p className="ask-labna-answer">{researchRequired
          ? 'اسأل لَبِنة متاح حاليًا لحسابات البالغين المصرّح لها بالمراجعة.'
          : 'هلا! وش ودّك تعرف عن عوالم لَبِنة؟'}</p>
        {turns.map(({ question: text, reply }, index) => <div className="ask-labna-turn" key={index}>
          <p className="ask-labna-question">{text}</p>
          {reply && <div className="ask-labna-answer">
            <p>{reply.answer}</p>
            {reply.sources?.length ? <details className="ask-labna-sources">
              <summary>المصادر ({reply.sources.length})</summary>
              {reply.sources.map(source => {
                const reference = safeReference(source.reference);
                return <small key={source.id}>من الرحلة · {source.title}
                  {reference && <bdi dir="ltr">{reference}</bdi>}
                </small>;
              })}
            </details> : reply.source && <small>من الرحلة · {reply.source.title}</small>}
          </div>}
        </div>)}
        {loading && <p role="status">لَبِنة تفكّر…</p>}
        {error && <p role="alert">{error}</p>}
      </div>
      {!researchRequired && <div className="ask-labna-composer" role="group" aria-label="إرسال سؤال">
        <label htmlFor="ask-labna-input">سؤالك</label>
        <input id="ask-labna-input" value={question} onChange={event => setQuestion(event.target.value)} onKeyDown={event => {
          if (event.key === 'Enter' && !event.nativeEvent.isComposing) {
            event.preventDefault();
            void send();
          }
        }}
          placeholder="مثلًا، وش البكسل؟" maxLength={300} autoComplete="off" />
        <button type="button" onClick={() => void send()} disabled={disabled || loading || question.trim().length < 2}>إرسال</button>
      </div>}
    </dialog>
  </>;
}
