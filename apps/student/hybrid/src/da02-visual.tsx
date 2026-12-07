import { useState } from 'react';

const imageRoot = '../../../../curriculum/drafts/da-02/short-visual/images/';
const images = import.meta.glob<string>('../../../../curriculum/drafts/da-02/short-visual/images/*.jpg', {
  eager: true, query: '?inline', import: 'default',
});

type Option = { id: string; label: string };
type Card = { id: string; image: string; title?: string; text: string; options?: Option[] };
export type HumanVisualStep = {
  comparisons?: Card[]; interest?: string; example?: string; interestSource?: string;
  cards?: Card[]; practiceResult?: { selected: string[]; matched: boolean; messages: string[] };
};

function Illustration({ name }: { name: string }) {
  return <img className="da01-illustration" alt="" src={images[imageRoot + name + '.jpg']} />;
}

export function VisualDA02({ step, busy, send }: {
  step: HumanVisualStep & { phase: string; text: string | string[]; image?: string | null; options?: Option[]; number?: number };
  busy: boolean; send: (command: string, value?: string) => Promise<void>;
}) {
  const [selected, setSelected] = useState<string[]>(step.practiceResult?.selected ?? []);
  const [retrying, setRetrying] = useState(false);
  const result = retrying ? undefined : step.practiceResult;
  const advance = () => void send('next');
  return <section className="da01-visual da02-visual" data-section={step.phase}>
    {step.comparisons && <>
      <h3>اكتشف الفرق</h3>
      <div className="da01-practice-grid">
        {step.comparisons.map(card => <article key={card.id} className="da01-card">
          <Illustration name={card.image} /><strong>{card.title}</strong><p>{card.text}</p>
        </article>)}
      </div>
      <button className="primary" disabled={busy} onClick={advance}>شوف اقتراح لَبِنة</button>
    </>}
    {step.phase === 'human-interests' && <>
      <h3>وش تحب؟</h3>
      <Illustration name="04" />
      <p>{step.text}</p>
      <div className="discovery-options da02-interests">
        {step.options?.map(option => <button key={option.id} aria-pressed={step.interest === option.id}
          disabled={busy} onClick={() => void send('answer', option.id)}>{option.label}</button>)}
      </div>
      {step.example && <div className="discovery-dialogue" role="status">
        <p>{step.interestSource === 'profile' ? 'هذا اهتمام اخترته في ملفك.' : 'هذا اهتمام اخترته للمعاينة.'} {step.example}</p>
        <p>البرنامج ما قرأ أفكارك. استخدم الاختيار اللي وصل له.</p>
      </div>}
      <button className="primary" disabled={busy || !step.example} onClick={advance}>نجرب مع بعض</button>
    </>}
    {step.cards && <>
      <h3>نجرب مع بعض</h3><p>{step.text}</p>
      <div className="da01-practice-grid">
        {step.cards.map((card, i) => <article key={card.id} className="da01-card">
          <Illustration name={card.image} /><p>{card.text}</p>
          <div className="discovery-options" role="group" aria-label={card.text}>
            {card.options?.map(option => <button key={option.id} aria-pressed={selected[i] === option.id} disabled={busy}
              onClick={() => {
                setRetrying(true);
                setSelected(old => {
                  const next = [...old];
                  next[i] = option.id;
                  return next;
                });
              }}>{option.label}</button>)}
          </div>
        </article>)}
      </div>
      {result ? <div className="da01-feedback" role="status">
        <p>{result.matched ? 'أحسنت! فرّقت بين طرقهم.' : 'قريب! جرّب تفكّر مين سوّى كل خطوة.'}</p>
        {result.messages.map(message => <p key={message}>{message}</p>)}
        {!result.matched && <button className="secondary" onClick={() => setRetrying(true)}>أجرب مرة ثانية</button>}
        <button className="primary" disabled={busy} onClick={advance}>روح للتحدي</button>
      </div> : <button className="primary" disabled={busy || !step.cards.every((_, i) => selected[i])}
        onClick={() => void send('answer', selected.join(','))}>تأكد من اختياراتك</button>}
    </>}
    {step.number && <>
      <h3>التحدي</h3><p className="da01-count">السؤال {step.number} من ٤</p>
      {step.image && <Illustration name={step.image} />}
      <p>{step.text}</p>
      <div className="discovery-options">
        {step.options?.map(option => <button disabled={busy} key={option.id}
          onClick={() => void send('answer', option.id)}>{option.label}</button>)}
      </div>
    </>}
  </section>;
}
