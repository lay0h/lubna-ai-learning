import { useState } from 'react';

const imageRoot = '../../../../curriculum/drafts/da-03/short-visual/';
const images = import.meta.glob<string>('../../../../curriculum/drafts/da-03/short-visual/images/**/*.png', {
  eager: true, query: '?inline', import: 'default',
});

type Option = { id: string; label: string };
type Card = { id: string; title: string; image: string; text: string; options: Option[] };
type Pair = { id: string; title: string; labna: string; cards: { image: string; text: string; label: string }[] };
export type SafetyStep = {
  phase: string; text: string; title?: string; buttonLabel?: string; pairs?: Pair[]; cards?: Card[];
  closing?: string; number?: number; image?: string; instruction?: string; options?: Option[];
  canExplain?: boolean;
  practiceResult?: { selected: string[]; matched: boolean; messages: string[]; explanations?: string[] };
};

function Illustration({ path, alt }: { path: string; alt: string }) {
  return <img className="da01-illustration" alt={alt} src={images[imageRoot + path]} />;
}

export function VisualDA03({ step, busy, send }: {
  step: SafetyStep; busy: boolean; send: (command: string, value?: string) => Promise<void>;
}) {
  const [selected, setSelected] = useState<string[]>(step.practiceResult?.selected ?? []);
  const [retrying, setRetrying] = useState(false);
  const result = retrying ? undefined : step.practiceResult;
  const next = () => void send('next');
  return <section className="da01-visual da03-visual" data-section={step.phase}>
    {step.phase === 'safety-intro' && <>
      <p className="da01-intro">{step.text}</p>
      <button className="primary" disabled={busy} onClick={next}>{step.buttonLabel}</button>
    </>}
    {step.pairs && <>
      <h3>اكتشف</h3>
      <div className="da01-pairs">
        {step.pairs.map(pair => <section className="da03-pair" key={pair.id} aria-label={pair.title}>
          <h4>{pair.title}</h4>
          <div className="da01-pair">
            {pair.cards.map(card => <article key={card.image} className="da01-card">
              <Illustration path={card.image} alt={card.text} />
              <strong>{card.label}</strong><p>{card.text}</p>
            </article>)}
          </div>
          <p>{pair.labna}</p>
        </section>)}
      </div>
      <button className="primary" disabled={busy} onClick={next}>نجرب مع بعض</button>
    </>}
    {step.cards && <>
      <h3>نجرب مع بعض</h3><p>{step.text}</p>
      <div className="da01-practice-grid">
        {step.cards.map((card, i) => <article key={card.id} className="da01-card">
          <Illustration path={card.image} alt={card.text} />
          <strong>{card.title}</strong><p>{card.text}</p>
          <div className="discovery-options" role="group" aria-label={card.title}>
            {card.options.map(option => <button key={option.id} aria-pressed={selected[i] === option.id} disabled={busy}
              onClick={() => {
                setRetrying(true);
                setSelected(old => {
                  const nextSelection = [...old];
                  nextSelection[i] = option.id;
                  return nextSelection;
                });
              }}>{option.label}</button>)}
          </div>
        </article>)}
      </div>
      {result ? <div className="da01-feedback" role="status">
        <p>{result.matched ? 'أحسنت!' : 'خلّنا نشوف اختياراتك.'}</p>
        {result.messages.map(message => <p key={message}>{message}</p>)}
        {result.explanations ? <details open={step.canExplain}><summary>اشرح لي أكثر</summary>
          <ul>{result.explanations.map(explanation => <li key={explanation}>{explanation}</li>)}</ul>
        </details> : step.canExplain && <button className="secondary" disabled={busy}
          onClick={() => void send('explain')}>اشرح لي أكثر</button>}
        <p>{step.closing}</p>
        {!result.matched && <button className="secondary" onClick={() => setRetrying(true)}>أجرب مرة ثانية</button>}
        <button className="primary" disabled={busy} onClick={next}>روح للتحدي</button>
      </div> : <button className="primary" disabled={busy || !step.cards.every((_, i) => selected[i])}
        onClick={() => void send('answer', selected.join(','))}>تأكد من اختياراتك</button>}
    </>}
    {step.number && <>
      <h3>التحدي</h3><p className="da01-count">السؤال {step.number} من ٤</p>
      <p>{step.instruction}</p>
      {step.image && <Illustration path={step.image} alt={step.text} />}
      <h4>{step.title}</h4><p>{step.text}</p>
      <div className="discovery-options">
        {step.options?.map(option => <button disabled={busy} key={option.id}
          onClick={() => void send('answer', option.id)}>{option.label}</button>)}
      </div>
    </>}
  </section>;
}
