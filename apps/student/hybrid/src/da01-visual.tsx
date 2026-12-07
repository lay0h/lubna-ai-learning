import { useState } from 'react';

const imageRoot = '../../../../curriculum/drafts/da-01/short-visual/';
const images = import.meta.glob<string>('../../../../curriculum/drafts/da-01/short-visual/images/**/*.png', {
  eager: true, query: '?inline', import: 'default',
});

type Card = { id: string; image: string; text: string };
type TeachingCard = { id: string; image: string; title: string; description: string; classification: string };
export type VisualStep = {
  phase: string; text: string | string[];
  pairs?: TeachingCard[][]; cards?: Card[]; image?: string | null; number?: number;
  options?: { id: string; label: string }[];
  practiceResult?: { selected: string[]; matched: boolean; messages: string[] };
};

function Illustration({ path }: { path: string }) {
  return <img className="da01-illustration" alt="" src={images[imageRoot + path]} />;
}

export function VisualDA01({ step, busy, send }: {
  step: VisualStep; busy: boolean; send: (command: string, value?: string) => Promise<void>;
}) {
  const [selection, setSelection] = useState<string[]>(step.practiceResult?.selected ?? []);
  const [changed, setChanged] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const result = changed || retrying ? undefined : step.practiceResult;
  const next = () => void send('next');
  const headings: Record<string, string> = {
    'visual-intro': 'هلا من لَبِنة', 'visual-discover': 'اكتشف',
    'visual-practice': 'نجرب مع بعض', 'visual-assessment': 'التحدي',
  };
  return <section className="da01-visual" data-section={step.phase} aria-label={headings[step.phase]}>
    {step.phase !== 'visual-intro' && <h3>{headings[step.phase]}</h3>}
    {step.phase === 'visual-intro' && <>
      {(step.text as string[]).map(line => <p className="da01-intro" key={line}>{line}</p>)}
      <button className="primary" onClick={next} disabled={busy}>يلا نكتشف!</button>
    </>}
    {step.pairs && <>
      <div className="da01-pairs">
        {step.pairs.map((pair, index) => <div className="da01-pair" role="group" aria-label={'المقارنة ' + (index + 1)} key={pair[0].id}>
          {pair.map(card => <article className="da01-card" key={card.id}>
            <Illustration path={card.image} />
            <strong>{card.title}</strong>
            <small>{card.classification === 'ai' ? 'يستخدم الذكاء الاصطناعي' : 'ما يستخدم الذكاء الاصطناعي'}</small>
            <p>{card.description}</p>
          </article>)}
        </div>)}
      </div>
      <p>{step.text}</p>
      <button className="primary" onClick={next} disabled={busy}>نجرب مع بعض</button>
    </>}
    {step.cards && <>
      <p>{step.text}</p>
      <div className="da01-practice-grid">
        {step.cards.map(card => <button type="button" className="da01-card" aria-pressed={selection.includes(card.id)}
          key={card.id} disabled={busy} onClick={() => {
            setSelection(old => old.includes(card.id) ? old.filter(id => id !== card.id) : [...old, card.id]);
            setChanged(true);
          }}>
          <Illustration path={card.image} /><span>{card.text}</span>
        </button>)}
      </div>
      {result ? <div className="da01-feedback" role="status">
        <p>{result.matched ? 'أحسنت! اختياراتك كلها صحيحة.' : 'قريب! خلّنا نشوف كيف يشتغل الجهاز.'}</p>
        {result.messages.map(message => <p key={message}>{message}</p>)}
        {!result.matched && <button className="secondary" disabled={busy} onClick={() => setRetrying(true)}>أجرب مرة ثانية</button>}
        <button className="primary" disabled={busy} onClick={next}>روح للتحدي</button>
      </div> : <button className="primary" disabled={busy} onClick={async () => {
        await send('answer', selection.join(','));
      }}>تأكد من اختياراتك</button>}
    </>}
    {step.number && <>
      <p className="da01-count">السؤال {step.number} من ٤</p>
      {step.image && <Illustration path={step.image} />}
      <p>{step.text}</p><p>هل تستخدم هذه الوظيفة الذكاء الاصطناعي؟</p>
      <div className="discovery-options">
        {step.options?.map(option => <button disabled={busy} key={option.id}
          onClick={() => void send('answer', option.id)}>{option.label}</button>)}
      </div>
    </>}
  </section>;
}
